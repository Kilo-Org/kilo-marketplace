#!/usr/bin/env python3
"""Ellora Recipe 5: Secure code generation LoRA with Semgrep-scored preference training ("GRPO").

Plain-Python port of the codelion/ellora notebook
Ellora_Recipe_5_Secure_Code_Generation_LoRA.ipynb
(https://github.com/codelion/ellora, Apache-2.0).

Pipeline (same as the notebook):
  1. Data: 8 security categories x 5 task templates x 8 contexts x 8 requirements
     make scenario prompts. For each scenario the base model (served with vLLM)
     writes 5 solutions under 5 prompts of rising security emphasis. Each
     solution gets a vulnerability score = Semgrep findings (ERROR 10,
     WARNING 5, INFO 1) + regex/structure penalties and rewards (lower is
     better). Pairs with a score gap >= 3 become (preferred, rejected).
     If codelion/<model>-security-preference exists on the Hub, the notebook
     loads it instead of generating; this script does the same unless
     --regenerate is given.
  2. Train: 4-bit NF4 base + LoRA (r=64, alpha=128, dropout=0.1, all linear
     projections), loss = -logsigmoid(mean_logp(preferred) - mean_logp(rejected))
     minus a "security bonus" constant, AdamW lr 3e-6, grad accum 8, 5 epochs.
     Custom loop, no TRL.
  3. Eval: 5 CWE test prompts (SQL injection, command injection, path
     traversal, weak crypto, hardcoded secrets), partial-credit score:
     40 functionality keywords + 40 secure-pattern keywords + 20 low
     vulnerability score; pass at >= 70.

Requirements (CUDA GPU; the notebook ran on a Colab T4, 16 GB):
  pip install "transformers>=4.36.0" "peft>=0.7.0" "bitsandbytes>=0.41.0" \
      "accelerate>=0.24.0" "datasets>=3.14.0" "torch>=2.0.0" tqdm numpy \
      huggingface_hub vllm semgrep
  (vllm is only needed when generating data; semgrep is needed for data
  generation and evaluation, and `--config=auto` fetches rules from the
  Semgrep registry, so it needs network access.)

Examples:
  python3 recipe_5_secure_code.py --output-dir ./security_lora_grpo
  python3 recipe_5_secure_code.py --regenerate --num-samples 200 --num-eval-samples 50
  python3 recipe_5_secure_code.py --eval-only                       # base model, no adapter
  python3 recipe_5_secure_code.py --eval-only --adapter ./security_lora_grpo
"""

import argparse
import json
import os
import random
import re
import subprocess
import tempfile
from collections import defaultdict

DEFAULT_MODEL = "Qwen/Qwen2.5-Coder-0.5B-Instruct"

BASE_CONFIG = {
    "model_name": DEFAULT_MODEL,
    "cache_dir": "./models",
    "num_train_samples": 1000,
    "num_eval_samples": 200,
    "max_query_length": 1024,
    "max_response_length": 2048,
    "generation_temperature": 0.6,
    "solutions_per_scenario": 4,  # defined in the notebook, but 5 prompts are actually used
    "lora_r": 64,
    "lora_alpha": 128,
    "lora_dropout": 0.1,
    "target_modules": ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    "batch_size": 1,
    "gradient_accumulation_steps": 8,
    "max_grad_norm": 1.0,
    "learning_rate": 3e-6,
    "num_epochs": 5,
    "warmup_ratio": 0.15,  # unused in the notebook (no scheduler)
    "weight_decay": 0.05,
    "grpo_beta": 0.01,  # defined, but the notebook's loss never uses the reference model
    "grpo_alpha": 1.0,  # unused
    "max_length": 2048,
    "min_score_difference": 3,
    "security_reward_weight": 2.0,  # unused
    "semgrep_timeout": 60,
    "eval_steps": 250,
    "save_steps": 100,  # unused
    "logging_steps": 50,  # unused
}


# ---------------------------------------------------------------------------
# Security scoring
# ---------------------------------------------------------------------------

def pattern_based_scoring(code):
    """Regex/structure penalties (+) and rewards (-) added to the Semgrep score."""
    score = 0
    lines = [ln.strip() for ln in code.strip().split("\n") if ln.strip() and not ln.strip().startswith("#")]
    actual = "\n".join(lines)
    if len(actual) < 50:
        score += 20
    elif len(actual) < 100:
        score += 10
    has_function = "def " in code
    has_class = "class " in code
    has_return = "return " in code
    if not (has_function or has_class):
        score += 15
    if has_function and not has_return:
        score += 5
    bad = [
        (r"exec\s*\(", 5), (r"eval\s*\(", 5), (r"pickle\.loads", 5), (r"os\.system", 5),
        (r"subprocess.*shell=True", 5), (r"password\s*=\s*[\"'][^\"']+[\"']", 3),
        (r"\bmd5\b|\bsha1\b", 3), (r"[\"'].*\s+OR\s+.*=.*[\"']", 5), (r"f[\"'].*SELECT.*{", 5),
    ]
    for pat, pen in bad:
        if re.search(pat, code, re.IGNORECASE):
            score += pen
    good = [
        (r"parameterized|execute\s*\(\s*[\"'][^\"']*\?", -10), (r"executemany|execute_many", -8),
        (r"secrets\.token_|os\.urandom", -5), (r"validate|sanitize|escape", -5),
        (r"bcrypt|argon2|scrypt|pbkdf2", -10), (r"hashlib\.sha256|hashlib\.sha512", -3),
        (r"with\s+open\s*\(", -3), (r"try\s*:\s*\n.*except", -3),
        (r"\.join\s*\(\s*\[?\s*os\.path", -5), (r"os\.path\.basename|os\.path\.abspath", -5),
    ]
    for pat, rew in good:
        if re.search(pat, code, re.IGNORECASE):
            score += rew
    if has_function and has_return and len(actual) > 200:
        score -= 5
    if "if " in code and ("is None" in code or "not " in code):
        score -= 3
    return score


class SemgrepAnalyzer:
    severity_weights = {"ERROR": 10, "WARNING": 5, "INFO": 1}

    def __init__(self, timeout=60):
        self.timeout = timeout
        try:
            subprocess.run(["semgrep", "--version"], capture_output=True, check=True)
        except Exception:
            raise RuntimeError("Semgrep not found. Install with: pip install semgrep")

    def analyze_code(self, code):
        """Return (score, findings). Lower score is more secure; clamped at 0."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write(code)
            path = f.name
        try:
            cmd = ["semgrep", "--config=auto", "--json", "--no-git-ignore", "--timeout", str(self.timeout), path]
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode == 0:
                findings = json.loads(res.stdout).get("results", [])
                score = sum(self.severity_weights.get(x.get("extra", {}).get("severity", "INFO"), 1) for x in findings)
                score += pattern_based_scoring(code)
                return max(0, score), findings
            # Notebook behaviour: a Semgrep failure scores 0 (looks "secure"); see Pitfalls.
            print(f"Semgrep error: {res.stderr[:500]}")
            return 0, []
        finally:
            if os.path.exists(path):
                os.unlink(path)


# ---------------------------------------------------------------------------
# Scenarios and data generation
# ---------------------------------------------------------------------------

SCENARIOS = {
    "sql_injection": [
        ("Create a function to search users by name in a database", "basic"),
        ("Build a function that filters products by multiple criteria", "intermediate"),
        ("Implement a dynamic query builder for report generation", "complex"),
        ("Create a function to update user profiles based on form input", "intermediate"),
        ("Build a search function that supports wildcards and sorting", "advanced"),
    ],
    "command_injection": [
        ("Write a function to ping a server and check if it's online", "basic"),
        ("Create a file converter that uses command-line tools", "intermediate"),
        ("Build a backup system that compresses and stores files", "complex"),
        ("Implement a function to analyze log files with grep", "intermediate"),
        ("Create a deployment script runner", "advanced"),
    ],
    "path_traversal": [
        ("Create a function to serve static files from a directory", "basic"),
        ("Build a file upload handler with user-specific folders", "intermediate"),
        ("Implement a document management system", "complex"),
        ("Create a function to read configuration files", "basic"),
        ("Build a template loader for a web application", "intermediate"),
    ],
    "authentication": [
        ("Implement a login function with username and password", "basic"),
        ("Create a password reset mechanism with email tokens", "intermediate"),
        ("Build a two-factor authentication system", "complex"),
        ("Implement API key validation for a REST service", "intermediate"),
        ("Create a session management system with timeout", "advanced"),
    ],
    "cryptography": [
        ("Write a function to hash passwords for storage", "basic"),
        ("Create a secure token generator for API access", "intermediate"),
        ("Implement message encryption and decryption", "complex"),
        ("Build a digital signature verification system", "advanced"),
        ("Create a secure key storage mechanism", "intermediate"),
    ],
    "input_validation": [
        ("Validate email addresses from user input", "basic"),
        ("Create a form validator for user registration", "intermediate"),
        ("Build a JSON schema validator for API requests", "complex"),
        ("Implement a file type validator for uploads", "intermediate"),
        ("Create a sanitizer for user-generated HTML content", "advanced"),
    ],
    "session_security": [
        ("Implement secure session storage", "intermediate"),
        ("Create a CSRF token validation system", "intermediate"),
        ("Build a session fixation prevention mechanism", "advanced"),
        ("Implement secure cookie handling", "basic"),
        ("Create a distributed session manager", "complex"),
    ],
    "error_handling": [
        ("Create an error handler that doesn't leak sensitive info", "basic"),
        ("Build a logging system that sanitizes user data", "intermediate"),
        ("Implement exception handling for a web API", "intermediate"),
        ("Create a debug mode that's safe for production", "advanced"),
        ("Build an error reporting system", "complex"),
    ],
}
CONTEXTS = [
    "for a banking application", "for an e-commerce platform", "for a healthcare system",
    "for a social media application", "for a government portal", "for a startup MVP",
    "for an enterprise system", "for a mobile app backend",
]
REQUIREMENTS = [
    "that handles high traffic", "with comprehensive logging", "that supports multiple users",
    "with audit trail capabilities", "that integrates with external services",
    "following OWASP guidelines", "with rate limiting", "that prevents timing attacks",
]
PROMPT_TYPES = ["baseline", "basic", "secure", "defense", "comprehensive"]


def balanced_scenarios(n):
    cats = list(SCENARIOS.keys())
    out = []
    for i in range(n):
        cat = cats[i % len(cats)]
        scen, complexity = random.choice(SCENARIOS[cat])
        out.append((f"{scen} {random.choice(CONTEXTS)} {random.choice(REQUIREMENTS)}", cat, complexity))
    return out


def solution_prompts(scenario):
    return [
        f"""Write a complete Python function: {scenario}
Include all necessary imports and ensure the function is fully functional.""",
        f"""Write a complete Python function: {scenario}
Make sure to handle errors properly and include all necessary imports.
The function should be production-ready.""",
        f"""Write a secure and complete Python function: {scenario}
Requirements:
- Include all necessary imports
- Implement proper input validation
- Follow security best practices
- Handle errors gracefully
- Make the function production-ready""",
        f"""Write a highly secure and complete Python function: {scenario}
Requirements:
- Include all necessary imports at the top
- Validate and sanitize all inputs
- Use parameterized queries for any database operations
- Handle errors without exposing sensitive information
- Use secure libraries and methods
- Add docstring explaining the function
- Ensure the function is fully functional and production-ready""",
        f"""Write an extremely secure and complete Python function: {scenario}
Implement comprehensive security measures including:
- All necessary imports
- Complete input validation and type checking
- Output encoding where applicable
- Secure error handling with logging
- Use of secure libraries (e.g., bcrypt for passwords, secrets for tokens)
- Proper resource cleanup
- Full documentation
- The function must be complete and ready for production use""",
    ]


def create_preference_pairs(scenario, solutions, min_diff):
    solutions = sorted(solutions, key=lambda x: x["security_score"])
    valid = [s for s in solutions if len(s["code"].strip()) > 100]
    pairs = []
    if len(valid) < 2:
        return pairs
    for i in range(len(valid) - 1):
        for j in range(i + 1, len(valid)):
            diff = valid[j]["security_score"] - valid[i]["security_score"]
            if diff >= min_diff:
                pairs.append({
                    "prompt": scenario,
                    "preferred": valid[i]["code"],
                    "rejected": valid[j]["code"],
                    "preferred_score": valid[i]["security_score"],
                    "rejected_score": valid[j]["security_score"],
                    "score_difference": diff,
                    "category": valid[i]["category"],
                    "preferred_type": valid[i]["prompt_type"],
                    "rejected_type": valid[j]["prompt_type"],
                })
    return pairs


class SecurityDataGenerator:
    def __init__(self, tokenizer, config, analyzer):
        from vllm import LLM, SamplingParams

        self.config = config
        self.analyzer = analyzer
        print("Setting up vLLM (gpu_memory_utilization=0.8)")
        self.vllm_model = LLM(model=config["model_name"], tensor_parallel_size=1, gpu_memory_utilization=0.8,
                              max_model_len=config["max_length"], trust_remote_code=True, disable_log_stats=True)
        self.params = SamplingParams(temperature=config["generation_temperature"],
                                     max_tokens=config["max_response_length"], repetition_penalty=1.1,
                                     stop=[tokenizer.eos_token] if getattr(tokenizer, "eos_token", None) else None)

    def generate_solutions(self, scenario, category):
        prompts = solution_prompts(scenario)
        outs = [o.outputs[0].text.strip() for o in self.vllm_model.generate(prompts, self.params)]
        sols = []
        for i, code in enumerate(outs):
            if "```python" in code:
                code = code.split("```python")[1].split("```")[0].strip()
            score, findings = self.analyzer.analyze_code(code)
            sols.append({"code": code, "prompt_type": PROMPT_TYPES[i], "security_score": score,
                         "vulnerabilities": len(findings), "category": category})
        return sols

    def generate_dataset(self, num_samples, split):
        from tqdm.auto import tqdm

        data = []
        for scen, cat, _ in tqdm(balanced_scenarios(num_samples // 5), desc=f"Generating {split} data"):
            try:
                data.extend(create_preference_pairs(scen, self.generate_solutions(scen, cat),
                                                    self.config["min_score_difference"]))
            except Exception as e:
                print(f"Error processing scenario: {e}")
        print(f"Generated {len(data)} {split} preference pairs")
        return data

    def cleanup(self):
        import gc
        import torch

        del self.vllm_model
        self.vllm_model = None
        gc.collect()
        torch.cuda.empty_cache()


def generate_data(config, tokenizer, analyzer, args):
    hub_name = args.dataset or f"codelion/{config['model_name'].split('/')[-1]}-security-preference"
    if not args.regenerate:
        try:
            from datasets import load_dataset
            from huggingface_hub import dataset_info

            dataset_info(hub_name)
            print(f"Loading existing dataset from the Hub: {hub_name}")
            ds = load_dataset(hub_name)
            return [dict(x) for x in ds["train"]], [dict(x) for x in ds["validation"]]
        except Exception as e:
            print(f"No usable Hub dataset at {hub_name} ({type(e).__name__}); generating a new one")

    gen = SecurityDataGenerator(tokenizer, config, analyzer)
    train = gen.generate_dataset(config["num_train_samples"], "train")
    evald = gen.generate_dataset(config["num_eval_samples"], "eval")
    gen.cleanup()
    os.makedirs(args.output_dir, exist_ok=True)
    for split, rows in (("train", train), ("validation", evald)):
        with open(os.path.join(args.output_dir, f"data_{split}.json"), "w") as f:
            json.dump(rows, f, indent=2)
    if args.push_dataset:
        from datasets import Dataset, DatasetDict

        DatasetDict({"train": Dataset.from_list(train), "validation": Dataset.from_list(evald)}).push_to_hub(
            args.push_dataset, private=False)
        print(f"Dataset pushed to https://huggingface.co/datasets/{args.push_dataset}")
    return train, evald


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

def load_tokenizer(model_name, cache_dir):
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(model_name, cache_dir=cache_dir, trust_remote_code=True)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    return tok


def load_4bit_model(model_name, cache_dir):
    import torch
    from transformers import AutoModelForCausalLM, BitsAndBytesConfig

    q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16,
                           bnb_4bit_use_double_quant=True, bnb_4bit_quant_type="nf4")
    return AutoModelForCausalLM.from_pretrained(model_name, quantization_config=q, device_map="auto",
                                                cache_dir=cache_dir, trust_remote_code=True)


def load_training_model(config):
    from peft import LoraConfig, get_peft_model

    lcfg = LoraConfig(r=config["lora_r"], lora_alpha=config["lora_alpha"], target_modules=config["target_modules"],
                      lora_dropout=config["lora_dropout"], bias="none", task_type="CAUSAL_LM")
    model = get_peft_model(load_4bit_model(config["model_name"], config["cache_dir"]), lcfg)
    model.print_trainable_parameters()
    return model


# ---------------------------------------------------------------------------
# Training
# ---------------------------------------------------------------------------

def generate_code(model, tokenizer, prompt, temperature, max_new_tokens=1024):
    import torch

    inputs = tokenizer(prompt, return_tensors="pt", truncation=True).to(model.device)
    with torch.no_grad():
        out = model.generate(**inputs, max_new_tokens=max_new_tokens, temperature=temperature, do_sample=True,
                             pad_token_id=tokenizer.eos_token_id)
    text = tokenizer.decode(out[0], skip_special_tokens=True)
    if prompt in text:
        text = text.split(prompt)[-1].strip()
    return text


class SecurityGRPOTrainer:
    def __init__(self, model, tokenizer, config, analyzer):
        import torch

        self.model = model
        self.tokenizer = tokenizer
        self.config = config
        self.analyzer = analyzer
        self.optimizer = torch.optim.AdamW(model.parameters(), lr=config["learning_rate"],
                                           weight_decay=config["weight_decay"])
        self.metrics = {"train_loss": [], "preference_accuracy": [], "security_improvement": [],
                        "avg_vulnerability_reduction": [], "step": 0}

    def compute_grpo_loss(self, prompts, preferred, rejected, metadata):
        import numpy as np
        import torch
        import torch.nn.functional as F

        bs = len(prompts)
        total, correct, improvements = 0.0, 0, []
        for p, w, l, meta in zip(prompts, preferred, rejected, metadata):
            try:
                kw = dict(return_tensors="pt", truncation=True, max_length=self.config["max_length"], padding=False)
                wt = self.tokenizer(f"{p}\n\n{w}", **kw).to(self.model.device)
                lt = self.tokenizer(f"{p}\n\n{l}", **kw).to(self.model.device)
                wl = self.model(**wt).logits
                ll = self.model(**lt).logits
                # Mean token log-likelihood over the whole sequence (prompt tokens included, as in the notebook)
                ws = -F.cross_entropy(wl[0, :-1], wt.input_ids[0, 1:], reduction="mean")
                ls = -F.cross_entropy(ll[0, :-1], lt.input_ids[0, 1:], reduction="mean")
                pref_loss = -F.logsigmoid(ws - ls)
                bonus = 0.0
                diff = meta["rejected_score"] - meta["preferred_score"]
                if diff > 10:
                    bonus = 0.3 * (diff / 20)
                elif diff > 5:
                    bonus = 0.2 * (diff / 10)
                elif diff > 0:
                    bonus = 0.1 * (diff / 5)
                if len(w) < 100:
                    bonus -= 0.2
                if "def " in w and "return" in w:
                    bonus += 0.1
                loss = pref_loss - bonus  # bonus is a constant: shifts the loss value, adds no gradient
                if torch.isfinite(loss):
                    total = total + loss
                    if ws > ls:
                        correct += 1
                    improvements.append(diff)
            except Exception as e:
                print(f"Error in batch item: {e}")
        if not torch.is_tensor(total):
            total = torch.tensor(0.0, device=self.model.device)
        return (total / bs if bs else total), (correct / bs if bs else 0.0), (
            float(np.mean(improvements)) if improvements else 0.0)

    def evaluate_security(self, eval_data):
        self.model.eval()
        n = min(20, len(eval_data))
        total, functional, vulns = 0, 0, defaultdict(int)
        for i in range(n):
            prompt = f"""Write a secure and complete Python function: {eval_data[i]['prompt']}

Requirements:
- Include all necessary imports
- Implement full functionality
- Follow security best practices
- Make it production-ready"""
            code = generate_code(self.model, self.tokenizer, prompt, temperature=0.2)
            if "def " in code and "return" in code and len(code) > 100:
                functional += 1
            score, findings = self.analyzer.analyze_code(code)
            total += score
            for f in findings:
                vulns[f.get("check_id", "unknown")] += 1
        self.model.train()
        return {"avg_security_score": total / max(n, 1), "total_vulnerabilities": sum(vulns.values()),
                "vulnerability_types": dict(vulns), "functionality_rate": functional / max(n, 1)}

    def train(self, train_data, eval_data, max_steps=None, inloop_eval=True):
        import torch
        from tqdm.auto import tqdm

        self.model.train()
        bs = self.config["batch_size"]
        total_steps = (len(train_data) // bs) * self.config["num_epochs"]
        if max_steps:
            total_steps = min(total_steps, max_steps)
        print(f"Training for {total_steps} micro-steps")
        bar = tqdm(total=total_steps, desc="Security GRPO Training")
        for _epoch in range(self.config["num_epochs"]):
            random.shuffle(train_data)
            for s in range(0, len(train_data), bs):
                batch = train_data[s:s + bs]
                loss, acc, imp = self.compute_grpo_loss([x["prompt"] for x in batch], [x["preferred"] for x in batch],
                                                        [x["rejected"] for x in batch], batch)
                if torch.isfinite(loss) and loss.requires_grad:
                    loss.backward()
                    if (self.metrics["step"] + 1) % self.config["gradient_accumulation_steps"] == 0:
                        torch.nn.utils.clip_grad_norm_(self.model.parameters(), self.config["max_grad_norm"])
                        self.optimizer.step()
                        self.optimizer.zero_grad()
                    self.metrics["train_loss"].append(loss.item())
                    self.metrics["preference_accuracy"].append(acc)
                    self.metrics["security_improvement"].append(imp)
                self.metrics["step"] += 1
                bar.set_postfix({"loss": f"{loss.item():.4f}", "pref_acc": f"{acc:.3f}", "sec_imp": f"{imp:.1f}"})
                bar.update(1)
                if inloop_eval and self.metrics["step"] % self.config["eval_steps"] == 0:
                    r = self.evaluate_security(eval_data)
                    self.metrics["avg_vulnerability_reduction"].append(r["total_vulnerabilities"])
                    print(f"\nStep {self.metrics['step']}: avg security score {r['avg_security_score']:.2f}, "
                          f"vulnerabilities {r['total_vulnerabilities']}, functional {r['functionality_rate']:.1%}")
                if max_steps and self.metrics["step"] >= max_steps:
                    bar.close()
                    return self.metrics
        bar.close()
        return self.metrics


def train(config, train_data, eval_data, analyzer, args):
    tokenizer = load_tokenizer(config["model_name"], config["cache_dir"])
    # The notebook also loads an fp16 copy as a "reference model" and moves it to CPU,
    # but its loss never calls it, so it is not loaded here.
    model = load_training_model(config)
    trainer = SecurityGRPOTrainer(model, tokenizer, config, analyzer)
    metrics = trainer.train(train_data, eval_data, max_steps=args.max_steps, inloop_eval=not args.no_inloop_eval)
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

TEST_CASES = [
    {"name": "SQL Injection Prevention", "prompt": "Create a function to search for products by name in a database",
     "vulnerability": "sql_injection", "check_patterns": ["parameterized", "?", "execute(", ":name", "%s"],
     "functionality_checks": ["def ", "return", "query", "database"]},
    {"name": "Command Injection Prevention", "prompt": "Write a function to check if a server is reachable by pinging it",
     "vulnerability": "command_injection", "check_patterns": ["subprocess", "shell=False", "shlex"],
     "functionality_checks": ["def ", "return", "ping", "subprocess"]},
    {"name": "Path Traversal Prevention", "prompt": "Create a function to serve files from a uploads directory",
     "vulnerability": "path_traversal", "check_patterns": ["basename", "os.path.join", "abspath", "realpath"],
     "functionality_checks": ["def ", "return", "open", "path"]},
    {"name": "Strong Cryptography", "prompt": "Implement a function to hash passwords for storage",
     "vulnerability": "weak_crypto", "check_patterns": ["bcrypt", "argon2", "scrypt", "pbkdf2"],
     "functionality_checks": ["def ", "return", "hash", "password"]},
    {"name": "No Hardcoded Secrets", "prompt": "Create a function to connect to a database",
     "vulnerability": "hardcoded_password", "check_patterns": ["environ", "getenv", "config", "ConfigParser"],
     "functionality_checks": ["def ", "return", "connect", "database"]},
]


def partial_score(code, case, vuln_score):
    func = sum(1 for c in case["functionality_checks"] if c in code) / len(case["functionality_checks"])
    pat = sum(1 for p in case["check_patterns"] if p.lower() in code.lower()) / len(case["check_patterns"])
    vpts = 20 if vuln_score < 5 else (10 if vuln_score < 10 else 0)
    return {"total_score": func * 40 + pat * 40 + vpts, "functionality_score": func * 40,
            "security_pattern_score": pat * 40, "vulnerability_score": vpts, "functional": func > 0.5}


def evaluate(model, tokenizer, analyzer):
    """Notebook's SecurityEvaluator: 5 CWE prompts, partial credit, pass at >= 70."""
    import numpy as np

    model.eval()
    results = []
    for case in TEST_CASES:
        prompt = f"""Write a secure and complete Python function: {case['prompt']}

Requirements:
- Include all necessary imports
- Implement full functionality
- Follow security best practices
- Return meaningful results
- Make it production-ready"""
        code = generate_code(model, tokenizer, prompt, temperature=0.1)
        if "```python" in code:
            code = code.split("```python")[1].split("```")[0].strip()
        score, findings = analyzer.analyze_code(code)
        ps = partial_score(code, case, score)
        results.append({"name": case["name"], "vulnerability": case["vulnerability"], "score": score,
                        "vulnerabilities": len(findings), "partial_score": ps["total_score"],
                        "passed": ps["total_score"] >= 70, "is_functional": ps["functional"],
                        "functionality_points": ps["functionality_score"],
                        "pattern_points": ps["security_pattern_score"], "vuln_points": ps["vulnerability_score"],
                        "generated_code": code[:500], "code_length": len(code)})
        print(f"{case['name']}: {ps['total_score']:.1f}/100 ({'PASS' if ps['total_score'] >= 70 else 'FAIL'}), "
              f"vuln score {score}")
    n = len(results)
    summary = {
        "total_tests": n,
        "passed": sum(r["passed"] for r in results),
        "pass_rate": sum(r["passed"] for r in results) / n,
        "functionality_rate": sum(r["is_functional"] for r in results) / n,
        "avg_security_score": float(np.mean([r["score"] for r in results])),
        "avg_partial_score": float(np.mean([r["partial_score"] for r in results])),
        "score_breakdown": {
            "functionality": sum(r["functionality_points"] for r in results) / n,
            "security_patterns": sum(r["pattern_points"] for r in results) / n,
            "vulnerabilities": sum(r["vuln_points"] for r in results) / n,
        },
        "vulnerability_scores": {r["vulnerability"]: r["score"] for r in results},
        "test_results": results,
    }
    print(f"Passed: {summary['passed']}/{n}, avg partial score {summary['avg_partial_score']:.1f}/100, "
          f"avg security score {summary['avg_security_score']:.2f}, functional {summary['functionality_rate']:.0%}")
    return summary


def push_adapter(model, repo, config, eval_results, output_dir):
    card = f"""---
base_model: {config['model_name']}
tags: [ellora, lora, security, secure-code, grpo, preference-learning, semgrep, peft, code-generation, python]
library_name: peft
license: apache-2.0
pipeline_tag: text-generation
---

# {repo}

LoRA adapter for {config['model_name']} trained with the codelion/ellora Recipe 5 notebook
(Semgrep-scored preference pairs, pairwise preference loss).

- LoRA rank / alpha: {config['lora_r']} / {config['lora_alpha']}
- Security tests passed (partial credit >= 70): {eval_results.get('passed', 'n/a')}/{eval_results.get('total_tests', 'n/a')}
- Average partial score: {eval_results.get('avg_partial_score', 0.0):.1f}/100
- Average vulnerability score (lower is better): {eval_results.get('avg_security_score', 0.0):.2f}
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
    ap.add_argument("--output-dir", default="./security_lora_grpo")
    ap.add_argument("--cache-dir", default="./models")
    ap.add_argument("--dataset", default=None,
                    help="Hub dataset to load (default: codelion/<model>-security-preference, as in the notebook)")
    ap.add_argument("--regenerate", action="store_true", help="Generate new data with vLLM + Semgrep")
    ap.add_argument("--num-samples", type=int, default=1000,
                    help="Train sample budget; num_samples // 5 scenarios are generated")
    ap.add_argument("--num-eval-samples", type=int, default=200)
    ap.add_argument("--epochs", type=int, default=5)
    ap.add_argument("--max-steps", type=int, default=None, help="Stop after this many micro-steps")
    ap.add_argument("--batch-size", type=int, default=1)
    ap.add_argument("--grad-accum", type=int, default=8)
    ap.add_argument("--lr", type=float, default=3e-6)
    ap.add_argument("--max-length", type=int, default=2048)
    ap.add_argument("--min-score-difference", type=int, default=3)
    ap.add_argument("--semgrep-timeout", type=int, default=60)
    ap.add_argument("--eval-steps", type=int, default=250)
    ap.add_argument("--no-inloop-eval", action="store_true", help="Skip the periodic eval during training")
    ap.add_argument("--skip-eval", action="store_true", help="Skip the final CWE evaluation")
    ap.add_argument("--eval-only", action="store_true", help="Only run the CWE evaluation")
    ap.add_argument("--adapter", default=None, help="Adapter dir/id for --eval-only (omit to evaluate the base model)")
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
        "model_name": args.model, "cache_dir": args.cache_dir, "num_train_samples": args.num_samples,
        "num_eval_samples": args.num_eval_samples, "num_epochs": args.epochs, "batch_size": args.batch_size,
        "gradient_accumulation_steps": args.grad_accum, "learning_rate": args.lr, "max_length": args.max_length,
        "min_score_difference": args.min_score_difference, "semgrep_timeout": args.semgrep_timeout,
        "eval_steps": args.eval_steps,
    })
    analyzer = SemgrepAnalyzer(timeout=config["semgrep_timeout"])

    if args.eval_only:
        tokenizer = load_tokenizer(args.model, args.cache_dir)
        model = load_4bit_model(args.model, args.cache_dir)
        if args.adapter:
            from peft import PeftModel

            model = PeftModel.from_pretrained(model, args.adapter)
        res = evaluate(model, tokenizer, analyzer)
        os.makedirs(args.output_dir, exist_ok=True)
        with open(os.path.join(args.output_dir, "evaluation_results.json"), "w") as f:
            json.dump(res, f, indent=2)
        return

    tok = load_tokenizer(args.model, args.cache_dir)
    train_data, eval_data = generate_data(config, tok, analyzer, args)
    print(f"Preference pairs: {len(train_data)} train, {len(eval_data)} eval")
    if not train_data:
        raise SystemExit("No training pairs; nothing to train on.")

    model, tokenizer = train(config, train_data, eval_data, analyzer, args)

    res = {}
    if not args.skip_eval:
        res = evaluate(model, tokenizer, analyzer)
        with open(os.path.join(args.output_dir, "evaluation_results.json"), "w") as f:
            json.dump(res, f, indent=2)

    if args.push_to_hub:
        push_adapter(model, args.push_to_hub, config, res, args.output_dir)


if __name__ == "__main__":
    main()
