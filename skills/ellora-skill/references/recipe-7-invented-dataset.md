# Recipe 7: Zero to fine-tuned with an invented dataset

Describe the data in one sentence, have DataInventor write the rows, train a LoRA adapter on them, and compare it with the base model on held-out rows. The simplest recipe in the set and the best starting point for a new domain.

## Problem

Fine-tuning for a new domain usually starts with a dataset nobody has written yet. The recipe invents one from a plain-language request and checks honestly what a small adapter learns from it.

## Data generation

[DataInventor](https://huggingface.co/spaces/LocalLLaMA/data-inventor) (an open-source recreation of the "Invent a Dataset" workflow) takes a request, drafts a blueprint (topics, personas, question shapes), samples unique combinations, writes one message and one reply per combination, and filters cut-off, degenerate and near-duplicate rows. It works with any OpenAI-compatible endpoint.

The notebook trains on rows DataInventor already wrote: [LocalLLaMA/datainventor-support-banking](https://huggingface.co/datasets/LocalLLaMA/datainventor-support-banking), 200 banking support conversations from the request *"Dataset of customer service responses guiding users through credit card activation, blocking, and mortgage inquiries."* Columns: `prompt`, `completion`, `area`, `subtopic`, `topic`, `persona`, `shape`, `difficulty`, `language`. Prompts average 55 words, replies 295 words.

An optional cell invents fresh rows over HTTP (same calls in the scripts' `--invent`):

```
POST {DI_URL}/api/jobs  {"format": "instruction", "request": "...", "languages": ["English"],
                         "domains": [], "subdomains": [], "constraints": "", "rows": 200}
GET  {DI_URL}/api/jobs/{id}                 -> state, count, target, rejected
GET  {DI_URL}/api/jobs/{id}/download?format=jsonl
```

The hosted app (`https://codelion-data-inventor.hf.space`) allows up to 200 rows per run and two jobs at a time. It can also be run locally against any OpenAI-compatible server. `format: "preference"` gives chosen / rejected pairs for DPO. Ask the user before sending their request to a hosted service.

Split: `train_test_split(test_size=30, seed=42)`, giving 170 train and 30 held-out rows that are never trained on.

## Base model(s)

`Qwen/Qwen2.5-1.5B-Instruct` (fp16 on a 16 GB T4).

## Training settings

| Setting | Value |
|---|---|
| Method | Supervised LoRA with PEFT and the Transformers `Trainer` |
| Formatting | One user turn in the model's chat template; loss masked (-100) on prompt tokens, so only reply tokens (+ EOS) are learned |
| LoRA r / alpha / dropout | 16 / 32 / 0.05 |
| Target modules | q, k, v, o, gate, up, down projections (18.5M trainable, 1.18%) |
| Adapter dtype | fp32 adapter weights on an fp16 frozen base, gradient checkpointing |
| Epochs | 2 |
| Batch | 2 per device, gradient accumulation 4 (effective 8) |
| Learning rate | 2e-4, cosine, warmup 10% of steps (converted to steps), weight decay 0 |
| Max sequence length | 2048 (longest row about 1160 tokens, none truncated) |

## Evaluation

The same harness scores the base model and the adapter on the 30 held-out rows:

1. Reply loss and perplexity: token-weighted NLL of the reference reply given the prompt. This is what supervised fine-tuning optimizes and the most direct measure.
2. ROUGE-L F1 between greedy generations and the reference (style and structure, not correctness).
3. Embedding cosine (all-MiniLM-L6-v2) between generation and reference (rough topic match).
4. Side-by-side examples, and an optional pairwise LLM judge (`openai/gpt-oss-120b` via an OpenAI-compatible endpoint, positions alternated) that asks which reply is more helpful, accurate and safe.

Generation: greedy, max 768 new tokens, repetition penalty 1.05, same for both models.

## Reported results

As reported in the notebook (Colab T4, 30 held-out rows):

| Metric | Base | + LoRA |
|---|---|---|
| Reply loss | 1.744 | 1.470 |
| Perplexity | 5.72 | 4.35 |
| ROUGE-L F1 | 0.196 | 0.230 |
| Embedding cosine | 0.668 | 0.734 |
| Average reply words | 224 | 194 (reference 299) |

The adapter scored higher on 19/30 rows for ROUGE-L and 25/30 for embedding cosine. Held-out loss per epoch: 1.508, 1.477. Timings: load 9 s, base eval 98 s, training 202 s, adapter eval 146 s, 478 s in total. The judge cell was not run.

The notebook states its own limits: the rows were written by a model and never checked by a person, so the adapter learns that model's style and errors; overlap metrics measure closeness to the reference, not correctness; 30 rows is a small test set.

## Published artifacts

- Dataset: `LocalLLaMA/datainventor-support-banking`
- Adapter: `sandeep85/Qwen2.5-1.5B-Instruct-banking-support-lora` (listed in the codelion/ellora README)

## Hardware and dependencies

PyTorch route: `torch`, `transformers`, `peft>=0.11`, `accelerate>=0.30`, `datasets>=2.18`, `rouge_score`, `sentence-transformers`. A CUDA GPU with 16 GB is enough (free Colab T4). It runs on CPU in fp32, slowly. The notebook uninstalls Colab's `torchao` because recent PEFT rejects the old version.

Apple silicon route: `scripts/recipe_7_mlx.py` with `mlx-lm`, `datasets`, `rouge_score`. It keeps the data, split, LoRA shape, optimizer settings and reply-loss metric, and trains through `mlx_lm lora --mask-prompt`. It does not port the embedding metric or the judge; `--gen-rows N` adds greedy generations and ROUGE-L on N held-out rows. See the smoke-test numbers in the skill's README.md.

## Running it

```bash
# CUDA / CPU, notebook settings
python scripts/recipe_7_invented_dataset.py --output-dir ./banking_support_lora

# your own rows (prompt / completion JSONL)
python scripts/recipe_7_invented_dataset.py --dataset my_rows.jsonl --output-dir ./my_lora

# Apple silicon
python scripts/recipe_7_mlx.py --output-dir ./banking_mlx --gen-rows 10
```

Outputs: adapter, `evaluation_results.json`, and (PyTorch route) `heldout_predictions.jsonl` with base, adapter and reference replies side by side. `--push-to-hub REPO` pushes a private adapter; nothing is pushed by default.

- Colab: https://colab.research.google.com/github/codelion/ellora/blob/main/Ellora_Recipe_7_Zero_to_Fine_Tuned_with_an_Invented_Dataset.ipynb
- GitHub: https://github.com/codelion/ellora/blob/main/Ellora_Recipe_7_Zero_to_Fine_Tuned_with_an_Invented_Dataset.ipynb

## Pitfalls

- With 170 rows the adapter mostly learns style (length, structure, tone), not new facts. Read the side-by-side replies before claiming an improvement.
- Keep the held-out split fixed (seed 42) when comparing runs, and never train on it.
- A falling reply loss with a flat ROUGE-L is normal; reply loss is the primary signal.
- If held-out loss is still falling at the end, more rows or epochs may help; if it rises in epoch 2, cut epochs.
- Recent `transformers` removed `warmup_ratio`; the notebook converts it to `warmup_steps`.
- On MLX, keep bias correction on (the script does). MLX's Adam/AdamW default to no bias correction, and with lr 2e-4 a test run diverged (held-out reply loss 2.05 to 3.36) until it was enabled.
- Data invented by a model inherits that model's habits. For anything customer-facing, add the judge or a human review.
