# Recipe 4: Progressive long-context repository LoRA

Train one Unsloth QLoRA adapter through a curriculum of growing maximum sequence lengths (32K, 128K, 512K, 2M tokens) on repository-context question answering, with vLLM generating the answers.

## Problem

`Qwen/Qwen2.5-Coder-0.5B-Instruct` has a native context of 32,768 tokens, too short to hold a whole repository. The recipe loads the model with Unsloth at a 2M-token maximum length (Unsloth applies linear RoPE scaling) and fine-tunes a single adapter on progressively longer repository contexts, so the model sees long inputs during training.

## Data generation

1. **Repositories.** A curated list of small, medium and large GitHub repos. The code clones the first `repos_per_stage` (5) entries with `depth=1`: `pallets/flask`, `psf/requests`, `kennethreitz/requests-html`, `pallets/click`, `jazzband/pip-tools` (all Python). The same 5 repos are used at every stage.
2. **One context per repo per stage**, built by token-budget rules:
   - 32K: repo header, directory tree (depth 4, max 500 lines), summaries of up to 200 source files (line counts, first class and function names), dependency files, first 5000 characters of the README.
   - 128K: tree (depth 5), full text of up to 50 "important" files (entry points, config files, largest .py/.js files; each cut at 25,000 characters) until 90% of the budget, plus import lines across files; truncated to the budget by binary search.
   - 512K: file-type counts and line totals, then the largest source files (up to 200) until 85% of the budget, architecture hints, full dependency files.
   - 2M: complete file tree and every non-binary file in path order until 95% of the budget. Not truncated afterwards.
3. **Questions.** Each stage has 2 categories with 4 templates each, filled from fixed value lists. Stage 1: "Where is the {feature} functionality implemented in this repository?", "What are the main dependencies of this project?". Stage 2: "How does {module1} interact with {module2}?", "Explain the overall architecture of this repository.". Stage 3: "Analyze all uses of {pattern} throughout the entire codebase.", "Identify code duplication across the entire repository.". Stage 4: full architectural review, security audit, migration plans. 20 questions per repo per stage (10 per category).
4. **Answers.** The base model itself, served by vLLM (`max_model_len=32768`, `gpu_memory_utilization=0.7`), answers each question from a copy of the context cut to 28,000 tokens (stages 3 and 4 keep the first 70% and last 30% with a marker in between). Sampling: temperature 0.7, top_p 0.9, repetition penalty 1.1, up to 1024 tokens. Prompt: `You are analyzing a code repository. Based on the following repository context, answer the question accurately and comprehensively. ... Context: {context} Question: {question} Provide a detailed answer based on the repository context:`.
5. **Training text** keeps the full, untruncated stage context:
   `### System: You are a helpful coding assistant that understands large code repositories.` / `### User: Repository Context: {context} Question: {question}` / `### Assistant: {answer}`.

Totals in the notebook run: 4 stages x 5 repos x 20 = 400 examples, split 90/10 at random into 360 train and 40 test.

Context sizes actually built (tokens per repo, in the order above): 32K stage 2.5K to 8.4K; 128K stage 10.7K to 116K; 512K stage 12K to 148K (none came near 512K); 2M stage 245K, 525K, 797K, 2.84M and 3.18M (two exceed 2M).

## Base model(s)

- `Qwen/Qwen2.5-Coder-0.5B-Instruct` for both answer generation (vLLM, bf16) and training. Unsloth substituted its pre-quantized `unsloth/qwen2.5-coder-0.5b-instruct-bnb-4bit` and logged "kaiokendev's RoPE scaling of 61.035" to reach 2,000,000 tokens.

## Training settings

| Setting | Value |
|---|---|
| Method | Unsloth `FastLanguageModel` QLoRA + TRL `SFTTrainer`, one adapter trained stage after stage |
| Curriculum | Stage k trains on all train examples from stages 1..k (cumulative); eval set is test examples with stage length up to k |
| LoRA r / alpha / dropout | 64 / 128 / 0, rsLoRA on, bias none |
| Target modules | q, k, v, o, gate, up, down projections plus `embed_tokens` and `lm_head` (307M trainable parameters) |
| Learning rate | 2e-4, warmup 10 steps, weight decay 0.01, `adamw_8bit` |
| Batch | 1, gradient accumulation 4 |
| Epochs | 1 per stage (23, 47, 69 and 90 optimizer steps) |
| Max seq length per stage | 32,000 / 128,000 / 512,000 / 2,000,000 (`SFTTrainer max_seq_length`); packing on for stages up to 128K, off above |
| Model load | `max_seq_length=2,000,000` from the start, `rope_scaling=None` (Unsloth sets it), flash_attention_2, `use_cache=False` |
| Quantization | 4-bit (bitsandbytes via Unsloth), bf16 compute on H100 |
| Memory | Unsloth gradient checkpointing, `group_by_length=True`, `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` |
| Loss | Full text (no masking of context or prompt tokens) |

## Evaluation

The only measurements are the SFT training loss per stage and `trainer.evaluate()` loss on the held-out examples after each stage, plus wall time and peak GPU memory. There is no needle-in-a-haystack test, no question-answering accuracy, no generation from long inputs and no comparison with the base model.

## Reported results

As reported in the notebook (one NVIDIA H100 80GB, total 10.1 minutes of training):

| Stage | Train examples | Train loss | Eval loss | Time | Peak memory |
|---|---|---|---|---|---|
| 32K | 92 | 0.4882 | 0.0087 | 29 s | 4.7 GB |
| 128K | 185 | 0.0641 | 0.0039 | 62 s | 4.5 GB |
| 512K | 274 | 0.1327 | 0.0048 | 96 s | 4.5 GB |
| 2M | 360 | 0.0484 | 0.0036 | 416 s | 4.5 GB |

The README describes this as extending context "from 32K to 2M tokens (61x increase)" and has a table giving each stage a file capacity and use case ("~1000+ files", "Entire repositories"). What the notebook shows is narrower: the training `max_seq_length` was set to 2M and the run finished with low losses. It did not test whether the adapter can use information from long inputs. The longest real contexts at the "512K" stage were 148K tokens, and the notebook does not log the token lengths that reached the model in each step; a 4.5 GB peak and 7 minutes for 360 examples at the 2M stage on a 0.5B model are hard to reconcile with multi-million-token forward passes, so the effective training length is unverified. The near-zero eval losses are inflated by leakage (see Pitfalls). The ratio is 61x against 32,768 tokens; the notebook prints both 61x and 62x.

## Published artifacts

- Adapter: `codelion/qwen2-5-coder-0-5b-instruct-progressive-2000k-lora` (includes trained `embed_tokens` and `lm_head`, so it is large)
- Dataset: `codelion/Qwen2.5-Coder-0.5B-Instruct-progressive-2M-context` (train 360, test 40; columns `text`, `stage`, `stage_length`, `category`, `repository`)

## Hardware and dependencies

`unsloth`, `vllm`, `trl`, `peft`, `bitsandbytes`, `accelerate`, `transformers`, `datasets`, `gitpython`, `torch`, `numpy` (the notebook also installs matplotlib, seaborn, tree_sitter and pygments, unused by training). Versions in the run: unsloth 2025.7.5, transformers 4.53.2, vllm 0.9.2, torch 2.7.0+cu126. Target GPU: one H100 80GB. vLLM, Unsloth, flash-attention and bitsandbytes need Linux with an NVIDIA CUDA GPU; this does not run on Apple silicon as written. Data generation needs the GPU too (vLLM); building the contexts alone is CPU work but slow for the 2M stage.

## Running it

```bash
# notebook settings: clone 5 repos, 4 stages, 20 questions per repo per stage
python scripts/recipe_4_long_context.py --work-dir ./r4_work --output-dir ./r4_work/adapter

# train on the published dataset instead of generating
python scripts/recipe_4_long_context.py --use-hub-dataset --work-dir ./r4_work --output-dir ./r4_work/adapter

# small run on your own repositories, two stages
python scripts/recipe_4_long_context.py --repo-path /path/to/repoA --repo-path /path/to/repoB \
    --stages 32000,128000 --num-samples 4 --max-steps 10 --work-dir ./r4_small --output-dir ./r4_small/adapter

# per-stage eval loss for a saved adapter
python scripts/recipe_4_long_context.py --eval-only --adapter ./r4_work/adapter --work-dir ./r4_work
```

`--max-context` sets the length the model is loaded with (default: the largest stage). The dataset is saved to `<work-dir>/dataset`, the adapter and `training_metrics.json` to `--output-dir`. Nothing is pushed unless `--push-to-hub REPO` or `--push-dataset REPO` is given.

- Colab: https://colab.research.google.com/github/codelion/ellora/blob/main/Ellora_Recipe_4_Repository_Context_LoRA.ipynb
- GitHub: https://github.com/codelion/ellora/blob/main/Ellora_Recipe_4_Repository_Context_LoRA.ipynb

## Pitfalls

- **Eval leakage.** All 20 questions for a repo and stage share one identical context, and the 90/10 split is random over examples, so test contexts appear in training. With loss on every token, eval loss mostly measures memorized repository text. Split by repository if you want a held-out number.
- **No long-context capability test.** Add a retrieval or QA check (for example, questions whose answer is only in the second half of a 200K-token context) before claiming an extended window.
- **Weak labels.** Answers come from the 0.5B base model seeing at most 28K tokens; the notebook's sample answers restate the question instead of answering it. The training target at 128K+ is therefore not grounded in the parts of the context the generator never saw. A stronger answer model is the obvious upgrade.
- **The 2M builder reads `.git/`.** The file loop does not skip hidden directories and sorts by path, so `.git/` objects come first, and pack files are not on the binary extension list. This is the likely reason `psf/requests` reached 2.8M tokens after only 83 files. Skip `.git` (or anything not tracked) when reusing the code.
- **Quadratic preprocessing.** The 128K/512K/2M builders re-tokenize the whole accumulated context before adding each file, and truncation uses a binary search with full tokenization. Large repos take a long time on CPU.
- **Stage 3 never fills 512K** on small repos because only source-code extensions are included. Use bigger repos (the curated "medium"/"large" lists are defined but never used) if the stage should mean anything.
- **RoPE scaling is fixed at load time.** The model is loaded once with `max_seq_length=2,000,000`, so even the 32K stage trains with the scaled positions. The README's plain Transformers snippet loads the base model without that `rope_scaling`, which does not match training; load through Unsloth with the same `max_seq_length`, or set the matching `rope_scaling` yourself.
- **TRL API drift.** `SFTTrainer(tokenizer=..., dataset_text_field=..., max_seq_length=..., packing=...)` is the older signature that Unsloth's patched trainer accepted in mid-2025. Pin versions near the ones above or move these into `SFTConfig`.
- The notebook loads the Unsloth model before starting vLLM in the same process (vLLM takes 70% of GPU memory). The script generates data first, frees vLLM, then loads Unsloth, which needs less memory.
- `--stages` accepts 1 to 4 lengths: question templates and generation limits are indexed by stage number, and the context builder is chosen by length thresholds (32K, 128K, 512K, above).
