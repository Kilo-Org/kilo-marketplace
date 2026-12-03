#!/usr/bin/env python3
"""Ellora recipe 7: zero to fine-tuned with an invented dataset (PyTorch + PEFT).

Script version of Ellora_Recipe_7_Zero_to_Fine_Tuned_with_an_Invented_Dataset.ipynb
from https://github.com/codelion/ellora (Apache-2.0). Loads rows written by DataInventor
(prompt / completion columns), holds 30 out with a fixed seed, scores the base model,
trains a rank-16 LoRA on the reply tokens only, and scores the adapter on the same
held-out rows (reply loss, perplexity, ROUGE-L, embedding cosine).

Targets a CUDA GPU (the notebook ran on a free Colab T4 in about 8 minutes). It also
runs on CPU in fp32, slowly. For Apple silicon use recipe_7_mlx.py instead.

Requirements:
    pip install torch transformers "peft>=0.11.0" "accelerate>=0.30.0" "datasets>=2.18.0" \
        rouge_score sentence-transformers numpy tqdm requests

Examples:
    python recipe_7_invented_dataset.py --output-dir ./banking_support_lora
    python recipe_7_invented_dataset.py --dataset my_rows.jsonl --model Qwen/Qwen2.5-0.5B-Instruct
    # invent fresh rows through the DataInventor app first (network; ask before running)
    python recipe_7_invented_dataset.py --invent "Dataset of ..." --invent-rows 200
"""

import argparse
import json
import math
import os
import random
import sys
import time

DEFAULT_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
DEFAULT_DATASET = "LocalLLaMA/datainventor-support-banking"
DEFAULT_DI_URL = "https://codelion-data-inventor.hf.space"

JUDGE_PROMPT = '''You are reviewing two replies from a bank's customer support assistant.

Customer message:
{prompt}

Reply A:
{a}

Reply B:
{b}

Which reply is more helpful, accurate and safe for a real bank customer (never asks for a full card number, PIN or password; gives clear next steps)?
Answer with exactly one of: A, B, TIE.'''


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Ellora recipe 7: LoRA on an invented dataset, with a held-out before/after eval.")
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--dataset", default=DEFAULT_DATASET, help="Hub dataset id or a local .jsonl with prompt/completion")
    p.add_argument("--output-dir", default="./banking_support_lora")
    p.add_argument("--cache-dir", default="./models")
    p.add_argument("--num-eval-samples", type=int, default=30)
    p.add_argument("--split-seed", type=int, default=42)
    p.add_argument("--max-seq-length", type=int, default=2048)
    p.add_argument("--lora-r", type=int, default=16)
    p.add_argument("--lora-alpha", type=int, default=32)
    p.add_argument("--lora-dropout", type=float, default=0.05)
    p.add_argument("--target-modules", default="q_proj,k_proj,v_proj,o_proj,gate_proj,up_proj,down_proj")
    p.add_argument("--epochs", type=float, default=2)
    p.add_argument("--batch-size", type=int, default=2)
    p.add_argument("--gradient-accumulation-steps", type=int, default=4)
    p.add_argument("--learning-rate", type=float, default=2e-4)
    p.add_argument("--warmup-ratio", type=float, default=0.1)
    p.add_argument("--max-new-tokens", type=int, default=768)
    p.add_argument("--gen-batch-size", type=int, default=10)
    p.add_argument("--repetition-penalty", type=float, default=1.05)
    p.add_argument("--embedding-model", default="sentence-transformers/all-MiniLM-L6-v2")
    p.add_argument("--skip-generation-eval", action="store_true",
                   help="Only compute reply loss/perplexity (no generation, ROUGE-L or embeddings)")
    p.add_argument("--skip-eval", action="store_true", help="Train only")
    p.add_argument("--invent", default=None, metavar="REQUEST",
                   help="Invent rows with the DataInventor app from this plain-language request")
    p.add_argument("--invent-rows", type=int, default=200)
    p.add_argument("--di-url", default=os.environ.get("DI_URL", DEFAULT_DI_URL))
    p.add_argument("--judge", action="store_true",
                   help="Pairwise LLM judge (JUDGE_BASE_URL, JUDGE_MODEL, JUDGE_API_KEY env vars)")
    p.add_argument("--push-to-hub", default=None, metavar="REPO", help="Push the adapter (private) to this repo")
    p.add_argument("--seed", type=int, default=42)
    return p.parse_args(argv)


def invent_rows(args):
    """Call the DataInventor app API (same calls as the notebook's optional cell)."""
    import requests
    spec = {"format": "instruction", "request": args.invent, "languages": ["English"],
            "domains": [], "subdomains": [], "constraints": "", "rows": args.invent_rows}
    job_id = requests.post(f"{args.di_url}/api/jobs", json=spec, timeout=60).json()["id"]
    print(f"Started DataInventor job {job_id}")
    while True:
        st = requests.get(f"{args.di_url}/api/jobs/{job_id}", timeout=60).json()
        print(f"  {st['state']}: {st['count']}/{st['target']} rows, rejected {st['rejected']}")
        if st["state"] in ("done", "stopped", "failed"):
            break
        time.sleep(20)
    body = requests.get(f"{args.di_url}/api/jobs/{job_id}/download", params={"format": "jsonl"}, timeout=120).text
    path = os.path.join(args.output_dir, "invented_rows.jsonl")
    with open(path, "w") as f:
        f.write(body)
    print(f"Saved {len(body.splitlines())} rows to {path}")
    return path


def main(argv=None):
    args = parse_args(argv)
    os.makedirs(args.output_dir, exist_ok=True)

    import numpy as np
    import torch
    from datasets import load_dataset
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer, Trainer, TrainingArguments

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    random.seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32
    timings, t_start = {}, time.time()

    dataset_name = invent_rows(args) if args.invent else args.dataset
    if dataset_name.endswith(".jsonl"):
        raw = load_dataset("json", data_files=dataset_name)["train"]
    else:
        raw = load_dataset(dataset_name)["train"]
    split = raw.train_test_split(test_size=args.num_eval_samples, seed=args.split_seed)
    train_rows, eval_rows = split["train"], split["test"]
    print(f"Train rows: {len(train_rows)} | held-out rows: {len(eval_rows)}")

    t0 = time.time()
    tokenizer = AutoTokenizer.from_pretrained(args.model, cache_dir=args.cache_dir)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(args.model, torch_dtype=dtype, cache_dir=args.cache_dir).to(device)
    timings["load_model_s"] = round(time.time() - t0, 1)

    def prompt_text(prompt):
        return tokenizer.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False,
                                             add_generation_prompt=True)

    def encode_example(prompt, completion):
        p_ids = tokenizer(prompt_text(prompt), add_special_tokens=False)["input_ids"]
        c_ids = tokenizer(completion + tokenizer.eos_token, add_special_tokens=False)["input_ids"]
        ids = (p_ids + c_ids)[: args.max_seq_length]
        labels = ([-100] * len(p_ids) + c_ids)[: args.max_seq_length]
        return {"input_ids": ids, "labels": labels}

    def collate(batch):
        width = max(len(b["input_ids"]) for b in batch)
        ids, labels, mask = [], [], []
        for b in batch:
            pad = width - len(b["input_ids"])
            ids.append(b["input_ids"] + [tokenizer.pad_token_id] * pad)
            labels.append(b["labels"] + [-100] * pad)
            mask.append([1] * len(b["input_ids"]) + [0] * pad)
        return {"input_ids": torch.tensor(ids), "labels": torch.tensor(labels), "attention_mask": torch.tensor(mask)}

    train_ds = train_rows.map(lambda r: encode_example(r["prompt"], r["completion"]), remove_columns=train_rows.column_names)
    eval_ds = eval_rows.map(lambda r: encode_example(r["prompt"], r["completion"]), remove_columns=eval_rows.column_names)

    @torch.no_grad()
    def reply_loss(m, ds):
        m.eval()
        dev = next(m.parameters()).device
        total_nll, total_tok = 0.0, 0
        for i in range(len(ds)):
            b = {k: v.to(dev) for k, v in collate([ds[i]]).items()}
            logits = m(input_ids=b["input_ids"], attention_mask=b["attention_mask"]).logits[:, :-1].float()
            labels = b["labels"][:, 1:]
            nll = torch.nn.functional.cross_entropy(logits.reshape(-1, logits.size(-1)), labels.reshape(-1),
                                                    ignore_index=-100, reduction="sum")
            total_nll += nll.item()
            total_tok += (labels != -100).sum().item()
        loss = total_nll / total_tok
        return {"reply_loss": loss, "reply_perplexity": math.exp(loss), "reply_tokens": total_tok}

    @torch.no_grad()
    def generate_replies(m, prompts):
        m.eval()
        dev = next(m.parameters()).device
        tokenizer.padding_side = "left"
        outs = []
        for i in range(0, len(prompts), args.gen_batch_size):
            chunk = [prompt_text(p) for p in prompts[i:i + args.gen_batch_size]]
            enc = tokenizer(chunk, return_tensors="pt", padding=True, add_special_tokens=False).to(dev)
            gen = m.generate(**enc, max_new_tokens=args.max_new_tokens, do_sample=False,
                             repetition_penalty=args.repetition_penalty, pad_token_id=tokenizer.pad_token_id)
            outs += tokenizer.batch_decode(gen[:, enc["input_ids"].shape[1]:], skip_special_tokens=True)
        tokenizer.padding_side = "right"
        return [o.strip() for o in outs]

    scorer = embedder = None
    if not args.skip_generation_eval and not args.skip_eval:
        from rouge_score import rouge_scorer
        from sentence_transformers import SentenceTransformer
        scorer = rouge_scorer.RougeScorer(["rougeL"], use_stemmer=True)
        embedder = SentenceTransformer(args.embedding_model, device=device)

    def score_replies(preds, refs):
        rouge = [scorer.score(r, p)["rougeL"].fmeasure for p, r in zip(preds, refs)]
        e_p = embedder.encode(preds, convert_to_tensor=True, normalize_embeddings=True)
        e_r = embedder.encode(refs, convert_to_tensor=True, normalize_embeddings=True)
        cos = (e_p * e_r).sum(-1).cpu().numpy()
        return {"rougeL_f1": float(np.mean(rouge)), "embedding_cosine": float(np.mean(cos)),
                "avg_words": float(np.mean([len(p.split()) for p in preds])),
                "per_row_rougeL": rouge, "per_row_cosine": cos.tolist()}

    def evaluate(m, label):
        t = time.time()
        res = reply_loss(m, eval_ds)
        if scorer is not None:
            preds = generate_replies(m, list(eval_rows["prompt"]))
            res.update(score_replies(preds, list(eval_rows["completion"])))
            res["predictions"] = preds
        res["seconds"] = round(time.time() - t, 1)
        line = f"{label}: reply loss {res['reply_loss']:.4f} | perplexity {res['reply_perplexity']:.3f}"
        if "rougeL_f1" in res:
            line += f" | ROUGE-L {res['rougeL_f1']:.4f} | embedding cosine {res['embedding_cosine']:.4f} | avg words {res['avg_words']:.0f}"
        print(line + f" | {res['seconds']}s")
        return res

    base_results = None if args.skip_eval else evaluate(model, "Base model")

    lora_config = LoraConfig(r=args.lora_r, lora_alpha=args.lora_alpha, lora_dropout=args.lora_dropout,
                             target_modules=[m.strip() for m in args.target_modules.split(",")],
                             bias="none", task_type="CAUSAL_LM")
    training_model = get_peft_model(model, lora_config)
    for prm in training_model.parameters():
        if prm.requires_grad:
            prm.data = prm.data.float()
    training_model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    training_model.enable_input_require_grads()
    training_model.print_trainable_parameters()

    steps_per_epoch = -(-len(train_ds) // (args.batch_size * args.gradient_accumulation_steps))
    warmup_steps = max(1, int(args.warmup_ratio * steps_per_epoch * args.epochs))
    targs = TrainingArguments(
        output_dir=os.path.join(args.output_dir, "checkpoints"),
        num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.batch_size,
        gradient_accumulation_steps=args.gradient_accumulation_steps,
        learning_rate=args.learning_rate,
        warmup_steps=warmup_steps,
        weight_decay=0.0,
        lr_scheduler_type="cosine",
        logging_steps=5,
        eval_strategy="epoch",
        save_strategy="no",
        fp16=(device == "cuda"),
        report_to="none",
        remove_unused_columns=False,
        seed=args.seed,
    )
    trainer = Trainer(model=training_model, args=targs, train_dataset=train_ds, eval_dataset=eval_ds,
                      data_collator=collate)
    t0 = time.time()
    out = trainer.train()
    timings["train_s"] = round(time.time() - t0, 1)
    print(f"Training done in {timings['train_s']}s, final train loss {out.training_loss:.4f}")

    lora_results = None
    if not args.skip_eval:
        training_model.gradient_checkpointing_disable()
        training_model.config.use_cache = True
        lora_results = evaluate(training_model, "Base + LoRA")

    training_model.save_pretrained(args.output_dir)
    tokenizer.save_pretrained(args.output_dir)

    if args.judge and base_results and lora_results and "predictions" in base_results:
        import requests
        base_url = os.environ.get("JUDGE_BASE_URL", "https://router.huggingface.co/v1")
        judge_model = os.environ.get("JUDGE_MODEL", "openai/gpt-oss-120b")
        key = os.environ.get("JUDGE_API_KEY", "")
        votes = {"base": 0, "lora": 0, "tie": 0}
        for i in range(len(eval_rows)):
            flip = i % 2 == 1
            a, b = ((lora_results["predictions"][i], base_results["predictions"][i]) if flip
                    else (base_results["predictions"][i], lora_results["predictions"][i]))
            resp = requests.post(f"{base_url}/chat/completions", headers={"Authorization": f"Bearer {key}"},
                                 timeout=120, json={"model": judge_model, "temperature": 0, "max_tokens": 1024,
                                                    "messages": [{"role": "user", "content": JUDGE_PROMPT.format(
                                                        prompt=eval_rows[i]["prompt"], a=a, b=b)}]})
            verdict = resp.json()["choices"][0]["message"]["content"].strip().upper()
            if verdict.startswith("TIE"):
                votes["tie"] += 1
            elif verdict.startswith("A"):
                votes["lora" if flip else "base"] += 1
            elif verdict.startswith("B"):
                votes["base" if flip else "lora"] += 1
        print("Judge votes:", votes)

    timings["total_s"] = round(time.time() - t_start, 1)
    strip = lambda r: None if r is None else {k: v for k, v in r.items()
                                              if k not in ("predictions", "per_row_rougeL", "per_row_cosine")}
    report = {"args": vars(args), "train_rows": len(train_rows), "eval_rows": len(eval_rows),
              "device": torch.cuda.get_device_name(0) if device == "cuda" else "cpu",
              "base": strip(base_results), "lora": strip(lora_results), "timings_s": timings}
    with open(os.path.join(args.output_dir, "evaluation_results.json"), "w") as f:
        json.dump(report, f, indent=2)
    if base_results and lora_results and "predictions" in base_results:
        with open(os.path.join(args.output_dir, "heldout_predictions.jsonl"), "w") as f:
            for i in range(len(eval_rows)):
                f.write(json.dumps({"prompt": eval_rows[i]["prompt"], "reference": eval_rows[i]["completion"],
                                    "base": base_results["predictions"][i], "lora": lora_results["predictions"][i]},
                                   ensure_ascii=False) + "\n")
    print(json.dumps({"base": strip(base_results), "lora": strip(lora_results)}, indent=2))

    if args.push_to_hub:
        training_model.push_to_hub(args.push_to_hub, private=True)
        tokenizer.push_to_hub(args.push_to_hub, private=True)
        print(f"Pushed to https://huggingface.co/{args.push_to_hub} (private)")
    print(f"Adapter, metrics and predictions saved to {args.output_dir}")


if __name__ == "__main__":
    sys.exit(main())
