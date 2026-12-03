#!/usr/bin/env python3
"""Ellora recipe 7 on Apple silicon: LoRA on an invented dataset with mlx-lm.

An MLX port of the training and held-out evaluation in
Ellora_Recipe_7_Zero_to_Fine_Tuned_with_an_Invented_Dataset.ipynb
(https://github.com/codelion/ellora, Apache-2.0). Same data, same fixed-seed split
(30 held-out rows, seed 42), same LoRA shape (rank 16, alpha 32 -> mlx-lm scale 2.0,
dropout 0.05, every attention and MLP projection in every layer), same optimizer
settings (AdamW with bias correction, weight decay 0, lr 2e-4, batch 2 x accumulation
4, cosine schedule with 10% warmup),
loss on reply tokens only (--mask-prompt). Training runs through `mlx_lm lora`.

The held-out metric is the notebook's reply loss / perplexity: token-weighted NLL of
the reference reply given the chat-formatted prompt. --gen-rows N also generates
greedy replies for the first N held-out rows and reports ROUGE-L (needs rouge_score).
The notebook's embedding-similarity metric and LLM judge are not ported.

Requirements (Apple silicon, macOS):
    pip install mlx-lm datasets rouge_score

Examples:
    # notebook settings on the notebook's model (about 3 GB of weights in bf16)
    python recipe_7_mlx.py --output-dir ./banking_mlx

    # quick smoke test on a small model
    python recipe_7_mlx.py --model Qwen/Qwen2.5-0.5B-Instruct --epochs 1 \
        --gen-rows 5 --max-new-tokens 256 --output-dir ./banking_mlx_small
"""

import argparse
import json
import math
import os
import subprocess
import sys
import time

DEFAULT_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
DEFAULT_DATASET = "LocalLLaMA/datainventor-support-banking"


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Ellora recipe 7 with mlx-lm LoRA (Apple silicon).")
    p.add_argument("--model", default=DEFAULT_MODEL, help="HF id or local path of an MLX-loadable model")
    p.add_argument("--dataset", default=DEFAULT_DATASET, help="Hub dataset id or local .jsonl with prompt/completion")
    p.add_argument("--output-dir", default="./banking_support_lora_mlx")
    p.add_argument("--num-eval-samples", type=int, default=30)
    p.add_argument("--split-seed", type=int, default=42)
    p.add_argument("--max-train-rows", type=int, default=None, help="Use only the first N training rows")
    p.add_argument("--max-seq-length", type=int, default=2048)
    p.add_argument("--lora-r", type=int, default=16)
    p.add_argument("--lora-alpha", type=float, default=32)
    p.add_argument("--lora-dropout", type=float, default=0.05)
    p.add_argument("--num-layers", type=int, default=-1, help="Layers to adapt (-1 = all)")
    p.add_argument("--epochs", type=float, default=2)
    p.add_argument("--batch-size", type=int, default=2)
    p.add_argument("--grad-accumulation-steps", type=int, default=4)
    p.add_argument("--learning-rate", type=float, default=2e-4)
    p.add_argument("--warmup-ratio", type=float, default=0.1)
    p.add_argument("--grad-checkpoint", action="store_true", help="Lower memory, slower")
    p.add_argument("--gen-rows", type=int, default=0, help="Generate replies for the first N held-out rows")
    p.add_argument("--max-new-tokens", type=int, default=768)
    p.add_argument("--repetition-penalty", type=float, default=1.05)
    p.add_argument("--skip-eval", action="store_true")
    p.add_argument("--eval-only", action="store_true", help="Evaluate an existing adapter in OUTPUT_DIR/adapters")
    p.add_argument("--seed", type=int, default=42)
    return p.parse_args(argv)


def load_split(args):
    from datasets import load_dataset
    if args.dataset.endswith(".jsonl"):
        raw = load_dataset("json", data_files=args.dataset)["train"]
    else:
        raw = load_dataset(args.dataset)["train"]
    split = raw.train_test_split(test_size=args.num_eval_samples, seed=args.split_seed)
    train_rows, eval_rows = split["train"], split["test"]
    if args.max_train_rows:
        train_rows = train_rows.select(range(min(args.max_train_rows, len(train_rows))))
    return train_rows, eval_rows


def write_data(train_rows, eval_rows, data_dir):
    os.makedirs(data_dir, exist_ok=True)
    for name, rows in (("train", train_rows), ("valid", eval_rows)):
        with open(os.path.join(data_dir, f"{name}.jsonl"), "w") as f:
            for r in rows:
                f.write(json.dumps({"prompt": r["prompt"], "completion": r["completion"]}, ensure_ascii=False) + "\n")


def prompt_text(tokenizer, prompt):
    return tokenizer.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False,
                                         add_generation_prompt=True)


def reply_loss(model, tokenizer, rows, max_len):
    """Token-weighted NLL over reference reply tokens (as in the notebook)."""
    import mlx.core as mx
    import mlx.nn as nn
    total_nll, total_tok = 0.0, 0
    for r in rows:
        p_ids = tokenizer.encode(prompt_text(tokenizer, r["prompt"]), add_special_tokens=False)
        c_ids = tokenizer.encode(r["completion"] + tokenizer.eos_token, add_special_tokens=False)
        ids = (p_ids + c_ids)[:max_len]
        labels = ([-100] * len(p_ids) + c_ids)[:max_len]
        x = mx.array(ids)[None]
        logits = model(x)[:, :-1].astype(mx.float32)
        tgt = mx.array(labels[1:])[None]
        mask = tgt != -100
        ce = nn.losses.cross_entropy(logits, mx.where(mask, tgt, 0), reduction="none")
        total_nll += float((ce * mask).sum())
        total_tok += int(mask.sum())
    loss = total_nll / total_tok
    return {"reply_loss": loss, "reply_perplexity": math.exp(loss), "reply_tokens": total_tok}


def generate_replies(model, tokenizer, rows, args):
    from mlx_lm import generate
    from mlx_lm.sample_utils import make_logits_processors, make_sampler
    sampler = make_sampler(temp=0.0)
    procs = make_logits_processors(repetition_penalty=args.repetition_penalty)
    outs = []
    for r in rows:
        outs.append(generate(model, tokenizer, prompt_text(tokenizer, r["prompt"]),
                             max_tokens=args.max_new_tokens, sampler=sampler,
                             logits_processors=procs).strip())
    return outs


def evaluate(label, args, eval_rows, adapter_path=None):
    from mlx_lm import load
    t0 = time.time()
    model, tokenizer = load(args.model, adapter_path=adapter_path)
    res = reply_loss(model, tokenizer, eval_rows, args.max_seq_length)
    if args.gen_rows:
        rows = eval_rows.select(range(min(args.gen_rows, len(eval_rows))))
        preds = generate_replies(model, tokenizer, rows, args)
        res["predictions"] = preds
        res["avg_words"] = sum(len(p.split()) for p in preds) / len(preds)
        try:
            from rouge_score import rouge_scorer
            sc = rouge_scorer.RougeScorer(["rougeL"], use_stemmer=True)
            res["per_row_rougeL"] = [sc.score(r["completion"], p)["rougeL"].fmeasure for r, p in zip(rows, preds)]
            res["rougeL_f1"] = sum(res["per_row_rougeL"]) / len(preds)
        except ImportError:
            print("rouge_score not installed; skipping ROUGE-L")
    res["seconds"] = round(time.time() - t0, 1)
    line = f"{label}: reply loss {res['reply_loss']:.4f} | perplexity {res['reply_perplexity']:.3f}"
    if "rougeL_f1" in res:
        line += f" | ROUGE-L ({len(res['predictions'])} rows) {res['rougeL_f1']:.4f} | avg words {res['avg_words']:.0f}"
    print(line + f" | {res['seconds']}s", flush=True)
    del model
    return res


def train(args, n_train, data_dir, adapter_dir):
    micro_per_epoch = math.ceil(n_train / args.batch_size)
    iters = max(args.grad_accumulation_steps, int(round(micro_per_epoch * args.epochs)))
    updates = max(1, iters // args.grad_accumulation_steps)
    warmup = max(1, int(args.warmup_ratio * updates))
    cfg = {
        "lora_parameters": {"rank": args.lora_r, "scale": args.lora_alpha / args.lora_r,
                            "dropout": args.lora_dropout},
        # MLX's Adam/AdamW default to bias_correction=False, which makes the first few
        # hundred updates several times larger than PyTorch AdamW. With the notebook's
        # lr 2e-4 that diverged in testing, so match PyTorch here.
        "optimizer": "adamw",
        "optimizer_config": {"adamw": {"weight_decay": 0.0, "bias_correction": True}},
        "lr_schedule": {"name": "cosine_decay", "warmup": warmup,
                        "arguments": [args.learning_rate, max(1, updates - warmup), 0.0]},
    }
    cfg_path = os.path.join(args.output_dir, "lora_config.yaml")
    with open(cfg_path, "w") as f:  # JSON is valid YAML
        json.dump(cfg, f, indent=2)
    cmd = [sys.executable, "-m", "mlx_lm", "lora", "--model", args.model, "--train",
           "--data", data_dir, "--adapter-path", adapter_dir, "-c", cfg_path,
           "--mask-prompt", "--num-layers", str(args.num_layers),
           "--batch-size", str(args.batch_size), "--grad-accumulation-steps", str(args.grad_accumulation_steps),
           "--iters", str(iters), "--learning-rate", str(args.learning_rate),
           "--max-seq-length", str(args.max_seq_length), "--steps-per-report", "10",
           "--steps-per-eval", str(max(iters // 2, 1)), "--val-batches", "-1",
           "--save-every", str(iters), "--seed", str(args.seed)]
    if args.grad_checkpoint:
        cmd.append("--grad-checkpoint")
    print(f"Training: {iters} micro-batches = {updates} optimizer updates, warmup {warmup}")
    print(" ".join(cmd), flush=True)
    t0 = time.time()
    subprocess.run(cmd, check=True)
    return {"iters": iters, "updates": updates, "warmup": warmup, "train_s": round(time.time() - t0, 1)}


def main(argv=None):
    args = parse_args(argv)
    os.makedirs(args.output_dir, exist_ok=True)
    t_start = time.time()
    train_rows, eval_rows = load_split(args)
    print(f"Train rows: {len(train_rows)} | held-out rows: {len(eval_rows)}")
    data_dir = os.path.join(args.output_dir, "data")
    adapter_dir = os.path.join(args.output_dir, "adapters")
    write_data(train_rows, eval_rows, data_dir)

    report = {"args": vars(args), "train_rows": len(train_rows), "eval_rows": len(eval_rows)}
    if not args.skip_eval:
        report["base"] = evaluate("Base model", args, eval_rows)
    if not args.eval_only:
        report["training"] = train(args, len(train_rows), data_dir, adapter_dir)
    if not args.skip_eval:
        report["lora"] = evaluate("Base + LoRA", args, eval_rows, adapter_path=adapter_dir)
    report["total_s"] = round(time.time() - t_start, 1)

    with open(os.path.join(args.output_dir, "evaluation_results.json"), "w") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    if "base" in report and "lora" in report:
        b, l = report["base"], report["lora"]
        print(f"\nHeld-out reply loss {b['reply_loss']:.4f} -> {l['reply_loss']:.4f}, "
              f"perplexity {b['reply_perplexity']:.3f} -> {l['reply_perplexity']:.3f}")
        if "rougeL_f1" in b and "rougeL_f1" in l:
            print(f"ROUGE-L on {len(b['predictions'])} rows {b['rougeL_f1']:.4f} -> {l['rougeL_f1']:.4f}")
    print(f"Adapter in {adapter_dir}, report in {args.output_dir}/evaluation_results.json")


if __name__ == "__main__":
    main()
