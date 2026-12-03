# ellora-skill

An Agent Skill for fine-tuning a language model with a LoRA adapter, built from the seven
recipes in [codelion/ellora](https://github.com/codelion/ellora). Each recipe generates its
own training data (from the model itself, from real tool or code execution, or from a
one-sentence description), trains an adapter, and compares it with the base model on
held-out data.

| Recipe | Capability | Reference | Script |
|---|---|---|---|
| 1 | Recover accuracy lost to 4-bit quantization | [recipe-1](references/recipe-1-quantization-recovery.md) | `recipe_1_quantization_recovery.py` |
| 2 | Step-by-step reasoning in `<think>` tags | [recipe-2](references/recipe-2-reasoning-grpo.md) | `recipe_2_reasoning_grpo.py` |
| 3 | Tool calling over a codebase | [recipe-3](references/recipe-3-tool-calling.md) | `recipe_3_tool_calling.py` |
| 4 | Long repository context | [recipe-4](references/recipe-4-long-context.md) | `recipe_4_long_context.py` |
| 5 | Secure code by default | [recipe-5](references/recipe-5-secure-code.md) | `recipe_5_secure_code.py` |
| 6 | Execution awareness (variable states per line) | [recipe-6](references/recipe-6-execution-world-model.md) | `recipe_6_execution_world_model.py` |
| 7 | A new domain from an invented dataset | [recipe-7](references/recipe-7-invented-dataset.md) | `recipe_7_invented_dataset.py`, `recipe_7_mlx.py` |

The agent reads [SKILL.md](SKILL.md), picks the recipe for the user's goal, checks the
hardware, and follows the reference file.

## Hardware

The scripts are converted from the notebooks and target an NVIDIA GPU, as the notebooks
do (Colab T4, L4, A100 or H100). Recipes 1 to 6 use bitsandbytes 4-bit loading, and some use
vLLM, Unsloth or flash-attention, so they do not run on Apple silicon as written. Recipe 7
runs on CUDA or CPU with PEFT, and on Apple silicon with `recipe_7_mlx.py` (mlx-lm).

## What was tested

Every script parses and prints `--help` with plain `python3` and no packages installed.
The pure-Python parts were run without a model: recipe 3's data generation, recipe 5's
scoring function and recipe 6's execution tracer and reward. The GPU paths of recipes 1 to 7
were not run for this skill; they are described as tested in their original notebooks, and
the results in each reference file are what those notebooks reported.

### Smoke-tested on Apple silicon with MLX (recipe 7)

Machine: Apple M3 Max, 36 GB. mlx 0.32.4, mlx-lm 0.32.2, Python 3.12, 2026-11-08.

```bash
python scripts/recipe_7_mlx.py --model Qwen/Qwen2.5-0.5B-Instruct \
    --gen-rows 5 --max-new-tokens 384 --output-dir ./banking_mlx_small
```

Data: `LocalLLaMA/datainventor-support-banking`, the notebook's split (170 train, 30
held out, seed 42). Model: Qwen2.5-0.5B-Instruct in bf16 (the notebook uses the 1.5B).
LoRA rank 16, scale 2.0 (alpha 32), dropout 0.05 on all layers; 2 epochs = 170
micro-batches of 2, 42 optimizer updates; loss on reply tokens only.

| Held-out metric | Base | + LoRA |
|---|---|---|
| Reply loss (30 rows) | 2.052 | 1.795 |
| Reply perplexity (30 rows) | 7.78 | 6.02 |
| ROUGE-L F1 (first 5 rows, greedy, 384 tokens) | 0.161 | 0.229 |
| Average reply words (5 rows) | 197 | 178 |

Training took 268 s, the whole run 328 s, with about 2.6 GB resident memory (sampled RSS
of the processes). mlx-lm's own validation loss on the held-out rows went 2.117, 1.821,
1.785. One run, one seed, 5 rows for ROUGE-L, so treat it as a check that the pipeline
works and moves the metric in the expected direction, not as a benchmark.

A first attempt with mlx-lm's default optimizer diverged (held-out reply loss 2.05 to
3.36): MLX's Adam and AdamW default to `bias_correction=False`, which makes early updates
several times larger than PyTorch AdamW at the same learning rate. `recipe_7_mlx.py` now
sets AdamW with bias correction and weight decay 0, which matches the notebook.

## Source and license

Recipes, notebooks and published adapters: [codelion/ellora](https://github.com/codelion/ellora)
(Apache-2.0). This skill is Apache-2.0, like the rest of this repository.
