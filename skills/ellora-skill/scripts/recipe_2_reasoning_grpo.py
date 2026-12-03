#!/usr/bin/env python3
"""Ellora Recipe 2: Reasoning LoRA with self-rewarding preference training ("GRPO").

Plain-Python port of the codelion/ellora notebook
Ellora_Recipe_2_Reasoning_LoRA_with_Self-Rewarding_GRPO.ipynb
(https://github.com/codelion/ellora, Apache-2.0).

Pipeline (same as the notebook):
  1. Data: the base model (served with vLLM) writes reasoning problems from
     domain meta-prompts, then answers each problem 6 times (3 prompted to use
     <think></think> tags, 3 plain). Heuristic scores pick a preferred and a
     rejected response per problem. If a dataset named
     codelion/<model>-magpie-reasoning already exists on the Hub, the notebook
     loads it instead of generating; this script does the same unless
     --regenerate is given.
  2. Train: 4-bit NF4 base + LoRA (r=64, alpha=128, dropout=0.2, all linear
     projections), custom pairwise preference loss
     -logsigmoid(clamp(mean_logp(preferred) - mean_logp(rejected), -3, 3))
     plus beta * KL(policy || fp16 reference) on response tokens, AdamW,
     grad accumulation, grad clipping. Custom loop, no TRL.
  3. Eval: 5 fixed reasoning prompts, measures <think> tag usage rate,
     a keyword-based quality score (0-10) and response length.

Requirements (CUDA GPU; the notebook ran on a Colab L4, 24 GB):
  pip install "transformers>=4.36.0" "peft>=0.7.0" "bitsandbytes>=0.41.0" \
      "accelerate>=0.24.0" "datasets>=3.14.0" "torch>=2.0.0" tqdm numpy \
      huggingface_hub vllm
  (vllm is only needed when generating data.)

Examples:
  python3 recipe_2_reasoning_grpo.py --output-dir ./reasoning_lora_grpo
  python3 recipe_2_reasoning_grpo.py --regenerate --num-samples 200 --num-eval-samples 40
  python3 recipe_2_reasoning_grpo.py --eval-only --adapter ./reasoning_lora_grpo
  python3 recipe_2_reasoning_grpo.py --push-to-hub your-user/gemma-3-1b-it-reasoning-grpo-lora
"""

import argparse
import json
import os
import random
import re
from collections import defaultdict

DEFAULT_MODEL = "google/gemma-3-1b-it"

# Notebook CONFIG (values copied as-is; some keys are defined but unused there too)
BASE_CONFIG = {
    "model_name": DEFAULT_MODEL,
    "cache_dir": "./models",
    "num_train_samples": 1000,
    "num_eval_samples": 200,
    "max_query_length": 1024,
    "max_response_length": 2048,
    "generation_temperature": 0.6,
    "responses_per_prompt": 4,  # defined in the notebook, but generation actually uses 6
    "lora_r": 64,
    "lora_alpha": 128,
    "lora_dropout": 0.2,
    "target_modules": ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    "batch_size": 1,
    "gradient_accumulation_steps": 4,
    "max_grad_norm": 1.0,
    "learning_rate": 1e-5,
    "num_epochs": 2,
    "warmup_ratio": 0.1,  # unused in the notebook (no scheduler)
    "weight_decay": 0.05,
    "grpo_beta": 0.01,  # KL penalty weight
    "grpo_alpha": 1.0,  # unused in the notebook
    "max_length": 1024,
    "eval_steps": 50,
    "save_steps": 20,  # unused in the notebook
    "logging_steps": 10,  # unused in the notebook
    "think_tag_start": "<think>",
    "think_tag_end": "</think>",
}

THINK_PROMPT = (
    "Think step by step and use <think></think> tags to show your reasoning process."
    "\n\nProblem: {problem}\n\nResponse:"
)

TEST_PROMPTS = [
    "Solve this step by step: If a train travels 240 miles in 3 hours, and then increases its speed by 20 mph for the next 2 hours, how far does it travel in total?",
    "Analyze this logic puzzle: Three friends - Alice, Bob, and Charlie - each have a different favorite color (red, blue, green) and a different pet (cat, dog, bird). Alice doesn't like red. The person with the cat likes blue. Bob has a dog. Charlie doesn't have a bird. What color does each person like and what pet do they have?",
    "Explain the reasoning: Why would increasing the minimum wage potentially have both positive and negative economic effects?",
    "Problem solving: You have 12 balls that look identical, but one is slightly heavier. Using a balance scale only 3 times, how can you identify the heavier ball?",
    "Scientific analysis: If you drop a feather and a hammer on the moon, which hits the ground first and why?",
]


# ---------------------------------------------------------------------------
# Scoring functions (pure Python, copied from the notebook)
# ---------------------------------------------------------------------------

def assess_raw_quality(response):
    """Quality score without thinking-tag bias (used to pick best/worst candidates)."""
    score = 0.0
    word_count = len(response.split())
    if word_count >= 50:
        score += 3.0
    elif word_count >= 30:
        score += 2.0
    elif word_count >= 15:
        score += 1.0
    reasoning_words = [
        "because", "therefore", "since", "thus", "hence",
        "step", "first", "second", "next", "then", "finally",
        "analyze", "consider", "examine", "evaluate",
    ]
    reasoning_count = sum(1 for w in reasoning_words if w in response.lower())
    score += min(reasoning_count * 0.4, 3.0)
    structure_phrases = [
        "step by step", "first", "second", "in conclusion",
        "let me", "we can", "the answer is", "to solve this",
    ]
    structure_count = sum(1 for p in structure_phrases if p in response.lower())
    score += min(structure_count * 0.5, 2.0)
    if any(ch in response for ch in "=+-*/()[]{}|"):
        score += 1.5
    words = response.lower().split()
    if len(words) > 5:
        unique_ratio = len(set(words)) / len(words)
        if unique_ratio < 0.3:
            score -= 2.0
        elif unique_ratio > 0.7:
            score += 1.0
    return max(0.0, min(10.0, score))


def score_reasoning_quality(response, think_start="<think>", think_end="</think>"):
    """Self-reward used to order preference pairs (thinking tags weighted)."""
    score = 0.0
    if think_start in response and think_end in response:
        score += 5.0
        pattern = f"{re.escape(think_start)}(.*?){re.escape(think_end)}"
        matches = re.findall(pattern, response, re.DOTALL)
        if matches:
            content = " ".join(matches)
            n = len(content.split())
            if n > 20:
                score += 2.0
            elif n > 10:
                score += 1.0
            low = content.lower()
            if any(w in low for w in ["because", "therefore", "since", "thus", "hence"]):
                score += 1.0
            if any(w in low for w in ["step", "first", "next", "then", "finally"]):
                score += 1.0
            if any(w in low for w in ["analyze", "consider", "examine", "evaluate"]):
                score += 1.0
    else:
        score -= 2.0
    markers = [
        "step by step", "first", "second", "third", "because", "therefore",
        "since", "thus", "hence", "let me think", "reasoning", "analysis",
    ]
    for m in markers:
        if m in response.lower():
            score += 0.3
    if any(ch in response for ch in "=+-*/()[]{}|"):
        score += 0.5
    wc = len(response.split())
    if wc < 15:
        score -= 1.0
    elif wc > 30:
        score += 1.0
    return max(-2.0, score)


def simple_quality_score(response):
    """Evaluation quality score on a 0-10 scale (keyword heuristics)."""
    score = 0.0
    if len(response.strip()) > 10:
        score += 1.0
    wc = len(response.split())
    if wc >= 20:
        score += 2.0
    elif wc >= 10:
        score += 1.0
    reasoning_words = [
        "because", "therefore", "since", "thus", "hence",
        "step", "first", "second", "next", "then", "finally",
        "analyze", "consider", "solution", "answer", "result",
    ]
    rc = sum(1 for w in reasoning_words if w in response.lower())
    score += min(rc * 0.5, 2.0)
    if any(ch in response for ch in "=+-*/()"):
        score += 1.0
    if any(p in response.lower() for p in ["step by step", "let me", "we can", "the answer is"]):
        score += 1.0
    words = response.lower().split()
    if words:
        ur = len(set(words)) / len(words)
        if ur < 0.3:
            score -= 1.0
        elif ur > 0.7:
            score += 0.5
    return max(0.0, min(10.0, score))


# ---------------------------------------------------------------------------
# Model loading
# ---------------------------------------------------------------------------

def load_base_model(model_name, cache_dir):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    print(f"Loading base model (fp16): {model_name}")
    tokenizer = AutoTokenizer.from_pretrained(model_name, cache_dir=cache_dir, trust_remote_code=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        model_name,
        attn_implementation="eager",
        torch_dtype=torch.float16,
        device_map="auto",
        cache_dir=cache_dir,
        trust_remote_code=True,
    )
    return model, tokenizer


def load_4bit_model(model_name, cache_dir):
    import torch
    from transformers import AutoModelForCausalLM, BitsAndBytesConfig

    qcfg = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_compute_dtype=torch.float16,
        bnb_4bit_use_double_quant=True,
        bnb_4bit_quant_type="nf4",
    )
    return AutoModelForCausalLM.from_pretrained(
        model_name,
        attn_implementation="eager",
        quantization_config=qcfg,
        device_map="auto",
        cache_dir=cache_dir,
        trust_remote_code=True,
    )


def load_training_model(config):
    from peft import LoraConfig, get_peft_model

    print("Loading training model (INT4 NF4 + LoRA)")
    lora_config = LoraConfig(
        r=config["lora_r"],
        lora_alpha=config["lora_alpha"],
        target_modules=config["target_modules"],
        lora_dropout=config["lora_dropout"],
        bias="none",
        task_type="CAUSAL_LM",
    )
    model = load_4bit_model(config["model_name"], config["cache_dir"])
    model = get_peft_model(model, lora_config)
    model.print_trainable_parameters()
    return model


# ---------------------------------------------------------------------------
# Data generation
# ---------------------------------------------------------------------------

class ReasoningDataGenerator:
    """vLLM-based self-generated preference data (notebook's ReasoningDataGenerator)."""

    reasoning_domains = [
        "mathematics", "logic puzzles", "science", "programming",
        "philosophy", "ethics", "problem solving", "analysis",
        "planning", "decision making", "critical thinking", "strategy",
    ]
    prompts_by_domain = {
        "mathematics": ["Solve this step by step:", "Find the solution and explain your reasoning:",
                        "Calculate the following and show your work:"],
        "logic puzzles": ["Solve this logic puzzle:", "Figure out the answer to this riddle:",
                          "Reason through this step by step:"],
        "science": ["Explain the scientific principle behind:", "Analyze this scientific scenario:",
                    "Predict what would happen and explain why:"],
        "programming": ["Debug this code and explain the issue:", "Design an algorithm for:",
                        "Optimize this solution:"],
        "philosophy": ["Analyze this philosophical question:", "Consider the ethical implications of:",
                       "Examine this moral dilemma:"],
    }

    def __init__(self, tokenizer, config):
        from vllm import LLM, SamplingParams

        self.tokenizer = tokenizer
        self.config = config
        print("Setting up vLLM (gpu_memory_utilization=0.6)")
        self.vllm_model = LLM(
            model=config["model_name"],
            tensor_parallel_size=1,
            gpu_memory_utilization=0.6,
            max_model_len=config["max_length"],
            trust_remote_code=True,
            disable_log_stats=True,
        )
        self.sampling_params = SamplingParams(
            temperature=config["generation_temperature"],
            max_tokens=config["max_response_length"],
            repetition_penalty=1.1,
            stop=[tokenizer.eos_token] if getattr(tokenizer, "eos_token", None) else None,
        )

    def _generate_batch(self, prompts):
        try:
            outputs = self.vllm_model.generate(prompts, self.sampling_params)
            return [o.outputs[0].text.strip() for o in outputs]
        except Exception as e:  # notebook behaviour: placeholder on failure
            print(f"vLLM generation failed: {e}")
            return ["Generation failed"] * len(prompts)

    def cleanup(self):
        import gc
        import torch

        del self.vllm_model
        self.vllm_model = None
        gc.collect()
        torch.cuda.empty_cache()

    def generate_problems(self, n):
        domains = random.choices(self.reasoning_domains, k=n)
        meta_prompts = []
        for d in domains:
            base = random.choice(self.prompts_by_domain.get(d, ["Analyze and explain:"]))
            meta_prompts.append(f"Generate a {d} problem that requires step-by-step reasoning. Start with '{base}'")
        generated = self._generate_batch(meta_prompts)
        problems = []
        for i, (mp, g) in enumerate(zip(meta_prompts, generated)):
            problem = g[len(mp):].strip() if mp in g else g.strip()
            if len(problem) < 10:
                d = domains[i]
                base = random.choice(self.prompts_by_domain.get(d, ["Analyze and explain:"]))
                problem = f"{base} a {d} problem that requires reasoning."
            problems.append(problem)
        return problems

    def generate_responses(self, problems):
        ts, te = self.config["think_tag_start"], self.config["think_tag_end"]
        all_prompts, idx, types = [], [], []
        for pi, problem in enumerate(problems):
            for r in range(6):  # 3 thinking + 3 non-thinking
                if r < 3:
                    p = (f"Think step by step and use {ts}{te} tags to show your reasoning process."
                         f"\n\nProblem: {problem}\n\nResponse:")
                    t = "thinking"
                else:
                    p = f"Problem: {problem}\n\nResponse:"
                    t = "non_thinking"
                all_prompts.append(p)
                idx.append(pi)
                types.append(t)
        outs = self._generate_batch(all_prompts)
        grouped = [{"thinking": [], "non_thinking": []} for _ in problems]
        for resp, pi, t in zip(outs, idx, types):
            if ":" in resp:
                if t == "thinking" and "tags:" in resp:
                    resp = resp.split("tags:")[-1].strip()
                elif t == "non_thinking" and "answer:" in resp:
                    resp = resp.split("answer:")[-1].strip()
            grouped[pi][t].append({"response": resp, "raw_quality": assess_raw_quality(resp)})
        final = []
        for g in grouped:
            sel = []
            if g["thinking"]:
                sel.append(max(g["thinking"], key=lambda x: x["raw_quality"])["response"])
            if g["non_thinking"]:
                sel.append(min(g["non_thinking"], key=lambda x: x["raw_quality"])["response"])
            if len(sel) < 2:
                pool = g["thinking"] + g["non_thinking"]
                if len(pool) >= 2:
                    pool = sorted(pool, key=lambda x: x["raw_quality"], reverse=True)
                    sel = [pool[0]["response"], pool[-1]["response"]]
            final.append(sel)
        return final

    def is_valid_response(self, response):
        if len(response.strip()) < 20:
            return False
        if len(self.tokenizer.encode(response)) > self.config["max_length"]:
            return False
        words = response.lower().split()
        if words and len(set(words)) / len(words) < 0.3:
            return False
        ts, te = self.config["think_tag_start"], self.config["think_tag_end"]
        if ts in response:
            if te not in response:
                return False
            matches = re.findall(f"{re.escape(ts)}(.*?){re.escape(te)}", response, re.DOTALL)
            if matches and len(" ".join(matches).strip()) < 5:
                return False
        return True

    def generate_preference_data(self, num_samples, split="train"):
        from tqdm.auto import tqdm

        ts, te = self.config["think_tag_start"], self.config["think_tag_end"]
        dataset = []
        batch_size = 8
        for start in tqdm(range(0, num_samples, batch_size), desc=f"Generating {split} data"):
            n = min(start + batch_size, num_samples) - start
            try:
                problems = self.generate_problems(n)
                all_responses = self.generate_responses(problems)
                for problem, responses in zip(problems, all_responses):
                    if len(responses) < 2:
                        continue
                    valid, scores = [], []
                    for r in responses:
                        if self.is_valid_response(r):
                            valid.append(r)
                            scores.append(score_reasoning_quality(r, ts, te))
                    if len(valid) < 2:
                        continue
                    pairs = sorted(zip(valid, scores), key=lambda x: x[1], reverse=True)
                    pref, pref_s = pairs[0]
                    rej, rej_s = pairs[-1]
                    if pref_s - rej_s > 1.0:
                        dataset.append({
                            "prompt": problem,
                            "responses": valid,
                            "scores": scores,
                            "preferred_response": pref,
                            "rejected_response": rej,
                            "score_diff": pref_s - rej_s,
                            "has_thinking_preferred": ts in pref and te in pref,
                            "has_thinking_rejected": ts in rej and te in rej,
                            "thinking_advantage": (ts in pref) and not (ts in rej),
                        })
            except Exception as e:
                print(f"Error generating batch {start // batch_size + 1}: {e}")
        print(f"Generated {len(dataset)} valid {split} preference pairs from {num_samples} problems")
        return dataset


def load_hub_dataset(name):
    from datasets import load_dataset

    ds = load_dataset(name)
    return [dict(x) for x in ds["train"]], [dict(x) for x in ds["validation"]]


def generate_data(config, tokenizer, args):
    """Load the existing Hub dataset (notebook default) or generate a new one."""
    hub_name = args.dataset or f"codelion/{config['model_name'].split('/')[-1]}-magpie-reasoning"
    if not args.regenerate:
        try:
            from huggingface_hub import dataset_info

            dataset_info(hub_name)
            print(f"Loading existing dataset from the Hub: {hub_name}")
            return load_hub_dataset(hub_name)
        except Exception as e:
            print(f"No usable Hub dataset at {hub_name} ({type(e).__name__}); generating a new one")

    gen = ReasoningDataGenerator(tokenizer, config)
    train = gen.generate_preference_data(config["num_train_samples"], "train")
    evald = gen.generate_preference_data(config["num_eval_samples"], "eval")
    gen.cleanup()

    os.makedirs(args.output_dir, exist_ok=True)
    for split, rows in (("train", train), ("validation", evald)):
        with open(os.path.join(args.output_dir, f"data_{split}.json"), "w") as f:
            json.dump(rows, f, indent=2)
    if args.push_dataset:
        from datasets import Dataset, DatasetDict

        DatasetDict({"train": Dataset.from_list(train), "validation": Dataset.from_list(evald)}).push_to_hub(
            args.push_dataset, private=False
        )
        print(f"Dataset pushed to https://huggingface.co/datasets/{args.push_dataset}")
    return train, evald


# ---------------------------------------------------------------------------
# Training
# ---------------------------------------------------------------------------

class GRPOTrainer:
    """Notebook's custom 'GRPO' loop: pairwise logsigmoid preference loss + KL to an fp16 reference."""

    def __init__(self, ref_model, model, tokenizer, config):
        import torch

        self.ref_model = ref_model
        self.model = model
        self.tokenizer = tokenizer
        self.config = config
        self.optimizer = torch.optim.AdamW(
            self.model.parameters(), lr=config["learning_rate"], weight_decay=config["weight_decay"]
        )
        self.metrics = {"train_loss": [], "preference_accuracy": [], "thinking_tag_usage": [],
                        "avg_response_quality": [], "step": 0}

    def setup_reference_model(self):
        # The notebook keeps the fp16 base on CPU and moves it to GPU for each batch.
        self.ref_model = self.ref_model.to("cpu")
        self.ref_model.eval()
        for p in self.ref_model.parameters():
            p.requires_grad = False

    def _find_response_start(self, input_ids, separator="Response:"):
        sep = self.tokenizer.encode(separator, add_special_tokens=False)
        ids = input_ids.squeeze().tolist()
        for j in range(len(ids) - len(sep) + 1):
            if ids[j:j + len(sep)] == sep:
                return j + len(sep)
        return len(ids) // 2

    def _side(self, text, use_ref):
        """Return (length-normalised response log-prob, KL to reference) for one sequence."""
        import torch
        import torch.nn.functional as F

        dev = self.model.device
        toks = self.tokenizer(text, return_tensors="pt", truncation=True,
                              max_length=self.config["max_length"], padding=False).to(dev)
        if toks.input_ids.size(1) < 2:
            return None, None
        logits = self.model(**toks).logits
        logp = F.log_softmax(logits, dim=-1)[:, :-1, :]
        targets = toks.input_ids[:, 1:]
        start = self._find_response_start(toks.input_ids)
        mask = torch.zeros(toks.input_ids.size(1) - 1, dtype=torch.bool, device=dev)
        mask[max(0, start - 1):] = True
        if not mask.any():
            mask[-1] = True
        tok_logp = logp.gather(dim=-1, index=targets.unsqueeze(-1)).squeeze(-1)
        score = (tok_logp * mask.float()).sum() / mask.sum().float()

        kl = torch.tensor(0.0, device=dev)
        if use_ref:
            try:
                with torch.no_grad():
                    ref_logp = F.log_softmax(self.ref_model(**toks).logits, dim=-1)[:, :-1, :]
                # KL(policy || ref) per position, summed over vocab, averaged over response tokens.
                # Note: computed inside no_grad in the notebook, so it adds no gradient.
                with torch.no_grad():
                    kl_tok = (torch.exp(logp) * (logp - ref_logp)).sum(dim=-1)
                    kl = torch.clamp((kl_tok * mask.float()).sum() / mask.sum().float(), 0.0, 10.0)
            except Exception as e:
                print(f"Reference model pass failed: {e}")
                kl = torch.tensor(0.0, device=dev)
        torch.cuda.empty_cache()
        return score, kl

    def compute_grpo_loss(self, prompts, preferred, rejected):
        import torch
        import torch.nn.functional as F

        dev = self.model.device
        use_ref = False
        if self.ref_model is not None and self.config["grpo_beta"] > 0:
            try:
                self.ref_model = self.ref_model.to(dev)
                use_ref = True
                torch.cuda.empty_cache()
            except Exception as e:
                print(f"Could not move reference model to GPU: {e}")
        total, correct, valid = 0.0, 0, 0
        try:
            for p, w, l in zip(prompts, preferred, rejected):
                try:
                    ps, pkl = self._side(f"{p}\n\nResponse: {w}", use_ref)
                    if ps is None:
                        continue
                    rs, rkl = self._side(f"{p}\n\nResponse: {l}", use_ref)
                    if rs is None:
                        continue
                    if not (torch.isfinite(ps) and torch.isfinite(rs)):
                        continue
                    pref_loss = -F.logsigmoid(torch.clamp(ps - rs, -3.0, 3.0))
                    kl_pen = (pkl + rkl) / 2 if use_ref else torch.tensor(0.0, device=dev)
                    if not torch.isfinite(kl_pen):
                        kl_pen = torch.tensor(0.0, device=dev)
                    pair_loss = pref_loss + self.config["grpo_beta"] * kl_pen
                    if torch.isfinite(pair_loss):
                        total = total + pair_loss
                        valid += 1
                        if ps > rs:
                            correct += 1
                except Exception as e:
                    print(f"Error processing pair: {e}")
                    torch.cuda.empty_cache()
        finally:
            if use_ref:
                self.ref_model = self.ref_model.to("cpu")
                torch.cuda.empty_cache()
        if valid == 0:
            return torch.tensor(0.0, device=dev, requires_grad=True), 0.0
        return total / valid, correct / valid

    def evaluate_reasoning_quality(self, eval_data):
        import numpy as np
        import torch

        self.model.eval()
        n = min(20, len(eval_data))
        usage, scores = 0, []
        for i in range(n):
            prompt = THINK_PROMPT.format(problem=eval_data[i]["prompt"])
            inputs = self.tokenizer(prompt, return_tensors="pt", truncation=True, max_length=1024).to(self.model.device)
            try:
                with torch.no_grad():
                    out = self.model.generate(**inputs, max_new_tokens=512, temperature=0.2, do_sample=True,
                                              pad_token_id=self.tokenizer.eos_token_id,
                                              eos_token_id=self.tokenizer.eos_token_id, repetition_penalty=1.1)
                resp = self.tokenizer.decode(out[0], skip_special_tokens=True)
                if "Response:" in resp:
                    resp = resp.split("Response:")[-1].strip()
                if "<think>" in resp and "</think>" in resp:
                    usage += 1
                scores.append(simple_quality_score(resp))
            except Exception as e:
                print(f"Eval sample {i} failed: {e}")
                scores.append(0.0)
        self.model.train()
        return {"thinking_tag_usage_rate": usage / max(n, 1), "avg_quality_score": float(np.mean(scores)) if scores else 0.0}

    def train(self, train_data, eval_data, max_steps=None):
        import numpy as np
        import torch
        from tqdm.auto import tqdm

        self.setup_reference_model()
        self.model.train()
        bs = self.config["batch_size"]
        total_steps = (len(train_data) // bs) * self.config["num_epochs"]
        if max_steps:
            total_steps = min(total_steps, max_steps)
        print(f"Training for {total_steps} micro-steps (batch {bs}, grad accum "
              f"{self.config['gradient_accumulation_steps']})")
        bar = tqdm(total=total_steps, desc="GRPO Training")
        done = False
        for epoch in range(self.config["num_epochs"]):
            random.shuffle(train_data)
            losses, prefs = [], []
            for s in range(0, len(train_data), bs):
                batch = train_data[s:s + bs]
                loss, acc = self.compute_grpo_loss([x["prompt"] for x in batch],
                                                   [x["preferred_response"] for x in batch],
                                                   [x["rejected_response"] for x in batch])
                if torch.isfinite(loss) and loss.item() > 0:
                    loss.backward()
                    if (self.metrics["step"] + 1) % self.config["gradient_accumulation_steps"] == 0:
                        torch.nn.utils.clip_grad_norm_(self.model.parameters(), self.config["max_grad_norm"])
                        self.optimizer.step()
                        self.optimizer.zero_grad()
                    losses.append(loss.item())
                    prefs.append(acc)
                    self.metrics["train_loss"].append(loss.item())
                    self.metrics["preference_accuracy"].append(acc)
                else:
                    losses.append(0.0)
                    prefs.append(0.0)
                self.metrics["step"] += 1
                bar.set_postfix({"epoch": epoch + 1, "loss": f"{loss.item():.4f}", "pref_acc": f"{acc:.3f}"})
                bar.update(1)
                if self.metrics["step"] % self.config["eval_steps"] == 0 and not self.config.get("skip_inloop_eval"):
                    r = self.evaluate_reasoning_quality(eval_data)
                    self.metrics["thinking_tag_usage"].append(r["thinking_tag_usage_rate"])
                    self.metrics["avg_response_quality"].append(r["avg_quality_score"])
                    print(f"\nStep {self.metrics['step']}: thinking usage {r['thinking_tag_usage_rate']:.1%}, "
                          f"quality {r['avg_quality_score']:.2f}")
                if max_steps and self.metrics["step"] >= max_steps:
                    done = True
                    break
            valid = [x for x in losses if x > 0]
            print(f"\nEpoch {epoch + 1}: avg loss {np.mean(valid) if valid else 0.0:.4f}, "
                  f"avg preference accuracy {np.mean(prefs) if prefs else 0.0:.3f}")
            if done:
                break
        bar.close()
        return self.metrics


def train(config, train_data, eval_data, args):
    base_model, tokenizer = load_base_model(config["model_name"], config["cache_dir"])
    model = load_training_model(config)
    trainer = GRPOTrainer(base_model, model, tokenizer, config)
    metrics = trainer.train(train_data, eval_data, max_steps=args.max_steps)
    os.makedirs(args.output_dir, exist_ok=True)
    model.save_pretrained(args.output_dir)
    tokenizer.save_pretrained(args.output_dir)
    with open(os.path.join(args.output_dir, "training_metrics.json"), "w") as f:
        json.dump(metrics, f, indent=2)
    print(f"Adapter saved to {args.output_dir}")
    return model, tokenizer


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------

def evaluate(model, tokenizer):
    """Notebook's comprehensive_reasoning_evaluation on 5 fixed prompts."""
    import numpy as np
    import torch

    res = {"thinking_tag_usage": 0, "quality_scores": [], "response_lengths": [],
           "reasoning_patterns": defaultdict(int), "sample_responses": []}
    model.eval()
    for i, prompt in enumerate(TEST_PROMPTS):
        full = THINK_PROMPT.format(problem=prompt)
        inputs = tokenizer(full, return_tensors="pt", truncation=True, max_length=1024).to(model.device)
        try:
            with torch.no_grad():
                out = model.generate(**inputs, max_new_tokens=1024, temperature=0.2, do_sample=True,
                                     pad_token_id=tokenizer.eos_token_id, eos_token_id=tokenizer.eos_token_id,
                                     repetition_penalty=1.1)
            resp = tokenizer.decode(out[0], skip_special_tokens=True)
            if "Response:" in resp:
                resp = resp.split("Response:")[-1].strip()
            has = "<think>" in resp and "</think>" in resp
            res["thinking_tag_usage"] += int(has)
            q = simple_quality_score(resp)
            res["quality_scores"].append(q)
            res["response_lengths"].append(len(resp.split()))
            low = resp.lower()
            if "step" in low:
                res["reasoning_patterns"]["step_by_step"] += 1
            if any(w in low for w in ["because", "therefore", "since", "thus"]):
                res["reasoning_patterns"]["causal_reasoning"] += 1
            if any(w in low for w in ["first", "second", "third", "next", "then", "finally"]):
                res["reasoning_patterns"]["sequential_reasoning"] += 1
            res["sample_responses"].append({"prompt": prompt, "response": resp, "has_thinking": has, "quality_score": q})
        except Exception as e:
            print(f"Error evaluating prompt {i}: {e}")
            res["quality_scores"].append(0.0)
            res["response_lengths"].append(0)
    n = len(TEST_PROMPTS)
    out = {
        "thinking_usage_rate": res["thinking_tag_usage"] / n,
        "avg_quality_score": float(np.mean(res["quality_scores"])),
        "avg_response_length": float(np.mean(res["response_lengths"])),
        "reasoning_patterns": dict(res["reasoning_patterns"]),
        "sample_responses": res["sample_responses"],
    }
    print(f"Thinking tag usage: {out['thinking_usage_rate']:.1%}")
    print(f"Average quality score: {out['avg_quality_score']:.2f}")
    print(f"Average response length: {out['avg_response_length']:.0f} words")
    for k, v in out["reasoning_patterns"].items():
        print(f"  {k}: {v}/{n}")
    return out


def push_adapter(model, repo, config, eval_results, output_dir):
    card = f"""---
base_model: {config['model_name']}
tags: [ellora, lora, reasoning, chain-of-thought, grpo, thinking, preference-learning, peft]
library_name: peft
license: apache-2.0
pipeline_tag: text-generation
---

# {repo}

LoRA adapter for {config['model_name']} trained with the codelion/ellora Recipe 2 notebook
(self-generated preference pairs, pairwise preference loss with KL penalty) to use
`<think></think>` tags.

- LoRA rank / alpha: {config['lora_r']} / {config['lora_alpha']}
- Thinking tag usage (5 test prompts): {eval_results.get('thinking_usage_rate', 0.0):.1%}
- Average heuristic quality score: {eval_results.get('avg_quality_score', 0.0):.2f}

Prompt format: `Think step by step and use <think></think> tags to show your reasoning process.\\n\\nProblem: ...\\n\\nResponse:`
"""
    with open(os.path.join(output_dir, "README.md"), "w") as f:
        f.write(card)
    model.push_to_hub(repo, private=False)
    from huggingface_hub import upload_file

    upload_file(path_or_fileobj=os.path.join(output_dir, "README.md"), path_in_repo="README.md",
                repo_id=repo, repo_type="model")
    print(f"Adapter pushed to https://huggingface.co/{repo}")


# ---------------------------------------------------------------------------

def parse_args():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default=DEFAULT_MODEL, help="Base model HF id (default: %(default)s)")
    ap.add_argument("--output-dir", default="./reasoning_lora_grpo")
    ap.add_argument("--cache-dir", default="./models")
    ap.add_argument("--dataset", default=None,
                    help="Hub dataset to load (default: codelion/<model>-magpie-reasoning, as in the notebook)")
    ap.add_argument("--regenerate", action="store_true", help="Generate new data with vLLM instead of loading the Hub dataset")
    ap.add_argument("--num-samples", type=int, default=1000, help="Training problems to generate (pairs kept after filtering are fewer)")
    ap.add_argument("--num-eval-samples", type=int, default=200)
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--max-steps", type=int, default=None, help="Stop after this many micro-steps")
    ap.add_argument("--batch-size", type=int, default=1)
    ap.add_argument("--grad-accum", type=int, default=4)
    ap.add_argument("--lr", type=float, default=1e-5)
    ap.add_argument("--beta", type=float, default=0.01, help="KL penalty weight (grpo_beta)")
    ap.add_argument("--max-length", type=int, default=1024)
    ap.add_argument("--eval-steps", type=int, default=50)
    ap.add_argument("--no-inloop-eval", action="store_true", help="Skip the periodic eval during training")
    ap.add_argument("--skip-eval", action="store_true", help="Skip the final 5-prompt evaluation")
    ap.add_argument("--eval-only", action="store_true", help="Only run the 5-prompt evaluation")
    ap.add_argument("--adapter", default=None, help="Adapter dir/id for --eval-only (omit to evaluate the bare base model)")
    ap.add_argument("--push-dataset", default=None, metavar="REPO", help="Push generated data to this Hub dataset repo")
    ap.add_argument("--push-to-hub", default=None, metavar="REPO", help="Push the trained adapter to this Hub repo")
    ap.add_argument("--seed", type=int, default=42)
    return ap.parse_args()


def main():
    args = parse_args()

    import numpy as np
    import torch

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    if not torch.cuda.is_available():
        print("Warning: CUDA not available. bitsandbytes 4-bit and vLLM need an NVIDIA GPU.")

    config = dict(BASE_CONFIG)
    config.update({
        "model_name": args.model, "cache_dir": args.cache_dir,
        "num_train_samples": args.num_samples, "num_eval_samples": args.num_eval_samples,
        "num_epochs": args.epochs, "batch_size": args.batch_size,
        "gradient_accumulation_steps": args.grad_accum, "learning_rate": args.lr,
        "grpo_beta": args.beta, "max_length": args.max_length, "eval_steps": args.eval_steps,
        "skip_inloop_eval": args.no_inloop_eval,
    })

    if args.eval_only:
        from transformers import AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(args.model, cache_dir=args.cache_dir, trust_remote_code=True)
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token
        model = load_4bit_model(args.model, args.cache_dir)
        if args.adapter:
            from peft import PeftModel

            model = PeftModel.from_pretrained(model, args.adapter)
        results = evaluate(model, tokenizer)
        os.makedirs(args.output_dir, exist_ok=True)
        with open(os.path.join(args.output_dir, "evaluation_results.json"), "w") as f:
            json.dump(results, f, indent=2)
        return

    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(args.model, cache_dir=args.cache_dir, trust_remote_code=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    train_data, eval_data = generate_data(config, tok, args)
    print(f"Preference pairs: {len(train_data)} train, {len(eval_data)} eval")
    if not train_data:
        raise SystemExit("No training pairs; nothing to train on.")

    model, tokenizer = train(config, train_data, eval_data, args)

    results = {}
    if not args.skip_eval:
        results = evaluate(model, tokenizer)
        saved = {k: v for k, v in results.items() if k != "sample_responses"}
        saved["config"] = {k: v for k, v in config.items()}
        with open(os.path.join(args.output_dir, "evaluation_results.json"), "w") as f:
            json.dump(saved, f, indent=2)

    if args.push_to_hub:
        push_adapter(model, args.push_to_hub, config, results, args.output_dir)


if __name__ == "__main__":
    main()
