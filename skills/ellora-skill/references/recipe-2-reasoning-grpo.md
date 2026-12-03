# Recipe 2: Reasoning LoRA with Self-Rewarding GRPO

Teach a small instruct model to put its reasoning inside `<think></think>` tags, using preference pairs the model generates and scores itself.

## Problem

Small instruct models often answer reasoning questions without visible, structured working. The recipe trains a LoRA adapter that makes the model prefer responses with a `<think>` block, without any external reasoning dataset or human labels.

## Data generation

All data comes from the base model itself, served with vLLM (`gpu_memory_utilization=0.6`, temperature 0.6, `repetition_penalty=1.1`, up to 2048 new tokens). Prompts are raw text, no chat template. The notebook calls this "Magpie-style", but it is a two-step prompt chain rather than Magpie's template-prefix trick.

1. **Problems.** Pick a domain from 12 (mathematics, logic puzzles, science, programming, philosophy, ethics, problem solving, analysis, planning, decision making, critical thinking, strategy). Only 5 domains have their own opening phrases (for example "Solve this step by step:"); the rest fall back to "Analyze and explain:". Meta-prompt:
   `Generate a {domain} problem that requires step-by-step reasoning. Start with '{opening}'`
2. **Responses.** Each problem is answered 6 times: 3 with
   `Think step by step and use <think></think> tags to show your reasoning process.\n\nProblem: {problem}\n\nResponse:`
   and 3 with `Problem: {problem}\n\nResponse:`.
3. **Candidate selection.** A tag-blind heuristic (`_assess_raw_quality`: word count, reasoning words, structure phrases, math symbols, lexical diversity, 0 to 10) keeps the best thinking response and the worst non-thinking response.
4. **Self-reward and filtering.** `score_reasoning_quality` re-scores both: +5 if both tags are present (plus up to +5 for content inside the tags), -2 if not, +0.3 per reasoning marker, +0.5 for math symbols, +1/-1 for length. Responses must be at least 20 characters, at most `max_length` (1024) tokens and not too repetitive (unique-word ratio at least 0.3). A pair is kept only if the score gap is greater than 1.0.

Batches of 8 problems. Config asks for 1000 train and 200 eval problems; filtering keeps far fewer pairs. The notebook first checks the Hub for `codelion/<model>-magpie-reasoning` and loads it if present. In the recorded run it loaded that dataset: **107 train and 24 validation pairs**. Note that `responses_per_prompt: 4` in the config is unused; the code always generates 6.

## Base model(s)

- `google/gemma-3-1b-it` (the only model run in the notebook; `--model` makes it configurable)

## Training settings

The method is called GRPO, but it is a custom PyTorch loop with a pairwise (DPO-like) loss on one preferred/rejected pair, not TRL's `GRPOTrainer` and not group-relative advantages.

| Setting | Value |
|---|---|
| Method | Custom loop: `-logsigmoid(clamp(s_pref - s_rej, -3, 3)) + beta * KL`, where `s` is the mean log-prob of response tokens (after `Response:`) |
| KL term | KL(policy, fp16 reference) on response tokens, clamped to [0, 10], beta (`grpo_beta`) = 0.01 |
| Reference model | Separate fp16 copy of the base model, kept on CPU and moved to GPU each step |
| Quantization | 4-bit NF4, double quant, fp16 compute (bitsandbytes); `attn_implementation="eager"` |
| LoRA r / alpha / dropout | 64 / 128 / 0.2, bias none |
| Target modules | q_proj, k_proj, v_proj, o_proj, gate_proj, up_proj, down_proj |
| Trainable params | 52,183,040 (4.96%) |
| Optimizer | torch AdamW, lr 1e-5, weight decay 0.05, no LR scheduler |
| Batch size / grad accumulation | 1 / 4 |
| Grad clipping | max norm 1.0 |
| Epochs | 2 (214 micro-steps on 107 pairs) |
| Max sequence length | 1024 tokens (prompt plus response, truncated) |
| In-loop eval | every 50 micro-steps |

`warmup_ratio`, `grpo_alpha`, `save_steps` and `logging_steps` appear in the config but are not used.

## Evaluation

- **In-loop:** every 50 steps, generate (temperature 0.2, 512 new tokens) for the first 20 eval prompts with the thinking prompt. Report thinking-tag usage rate (both `<think>` and `</think>` present) and mean `_simple_quality_score` (keyword heuristic, 0 to 10).
- **Final:** 5 fixed prompts (train distance, a colour/pet logic puzzle, minimum wage, 12-ball weighing, feather and hammer on the moon), 1024 new tokens, temperature 0.2. Reports thinking-tag usage, mean quality score, mean response length in words, and counts of step-by-step, causal and sequential keywords.

No answer correctness is checked. The quality score rewards keywords and length, not right answers.

## Reported results

As reported in the notebook (one run on a Colab L4):

| Point | Thinking tag usage | Quality score |
|---|---|---|
| Step 50 | 50% | 5.47 |
| Step 100 | 70% | 5.47 |
| Step 150 | 75% | 5.53 |
| Step 200 | 55% | 4.92 |
| Final 5-prompt eval | 60% | 5.60 (mean 454 words) |

Epoch 1: loss 0.6930, preference accuracy 0.505. Epoch 2: loss 0.4798, preference accuracy 0.766. Patterns: sequential 3/5, causal 2/5.

The README table lists Gemma-3-1B base at 0% thinking usage and 3.2 quality, and the adapter at 60% and 5.6 (the "75% quality boost" in the summary table). The base-model row is **not** produced anywhere in the notebook; only the adapter numbers match the notebook output. Treat all of these as single-run, heuristic numbers rather than guarantees. Sample outputs in the notebook show repeated or unclosed `<think>` blocks that still count as "uses thinking tags".

## Published artifacts

- Adapter: `codelion/gemma-3-1b-it-reasoning-grpo-lora` (pushed by the notebook, listed in the README)
- Dataset: `codelion/gemma-3-1b-it-magpie-reasoning` (train/validation splits)

## Hardware and dependencies

Notebook installs: `transformers>=4.36.0`, `peft>=0.7.0`, `bitsandbytes>=0.41.0`, `accelerate>=0.24.0`, `datasets>=3.14.0`, `torch>=2.0.0`, matplotlib, seaborn, tqdm, huggingface_hub, numpy, scipy, scikit-learn, vllm. The run used PyTorch 2.7.0+cu126 on an NVIDIA L4 (23.6 GB), Colab high-RAM shape. GPU memory after loading both models: about 3.2 GB allocated.

bitsandbytes 4-bit loading, vLLM and the `torch.cuda` calls need an NVIDIA CUDA GPU. As written it does not run on Apple silicon (MPS) or CPU. vLLM is only needed when generating new data.

## Running it

Script: `scripts/recipe_2_reasoning_grpo.py` (heavy imports load after argument parsing, so `--help` works without packages).

```bash
pip install "transformers>=4.36.0" "peft>=0.7.0" "bitsandbytes>=0.41.0" "accelerate>=0.24.0" \
    "datasets>=3.14.0" "torch>=2.0.0" tqdm numpy huggingface_hub vllm

# Default: load codelion/gemma-3-1b-it-magpie-reasoning, train 2 epochs, run the 5-prompt eval
python3 scripts/recipe_2_reasoning_grpo.py --output-dir ./reasoning_lora_grpo

# Generate fresh pairs with vLLM instead (smaller run)
python3 scripts/recipe_2_reasoning_grpo.py --regenerate --num-samples 200 --num-eval-samples 40

# Evaluate the base model (no adapter) or a trained adapter
python3 scripts/recipe_2_reasoning_grpo.py --eval-only
python3 scripts/recipe_2_reasoning_grpo.py --eval-only --adapter ./reasoning_lora_grpo

# Push only when asked
python3 scripts/recipe_2_reasoning_grpo.py --push-to-hub your-user/gemma-3-1b-it-reasoning-grpo-lora
```

Other flags: `--epochs`, `--max-steps`, `--batch-size`, `--grad-accum`, `--lr`, `--beta`, `--max-length`, `--eval-steps`, `--no-inloop-eval`, `--skip-eval`, `--dataset`, `--push-dataset REPO`. Generated data is written to `<output-dir>/data_train.json` and `data_validation.json`.

- Colab: https://colab.research.google.com/github/codelion/ellora/blob/main/Ellora_Recipe_2_Reasoning_LoRA_with_Self-Rewarding_GRPO.ipynb
- GitHub: https://github.com/codelion/ellora/blob/main/Ellora_Recipe_2_Reasoning_LoRA_with_Self-Rewarding_GRPO.ipynb

## Pitfalls

- **Reward hacking by format.** The self-reward gives +5 just for having both tags, so pairs mostly teach "emit `<think>`", not better reasoning. The eval check is also string presence, so nested or repeated `<think>` blocks count as success.
- **The KL term has no gradient.** It is computed inside `torch.no_grad()`, so it only shifts the reported loss. The notebook's own conclusion says "Disabled KL penalty", but the config keeps `grpo_beta=0.01`; in practice the reference model costs memory and a CPU-to-GPU copy every step for no training effect.
- **Few pairs survive.** 1000 requested problems became 107 training pairs in the published dataset. Expect strong filtering and plan sample counts accordingly.
- **Memory.** vLLM (60% of GPU), an fp16 base copy and a 4-bit training copy share one GPU during generation; free vLLM (`cleanup`) before training. Full-vocabulary log-softmax for KL is large at 1024 tokens.
- **Prompt format.** Training and eval use raw `Problem: ... Response:` text, not the Gemma chat template. Use the same format at inference.
- **Noisy metrics.** In-loop eval uses 20 samples at temperature 0.2 and swings between 50% and 75%; the final eval is 5 prompts. Re-run with seeds before drawing conclusions.
- **Response masking.** The response start is found by searching for the token ids of `Response:`; if tokenization differs, it falls back to the second half of the sequence.
