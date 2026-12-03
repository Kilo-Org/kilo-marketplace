# Recipe 6: Execution-Aware World Model Thinking LoRA

GRPO-trained LoRA on Qwen3-4B-Thinking-2507 that rewards the model for predicting line-by-line variable states that match a real Python execution trace (idea adapted from Meta's CWM, Code World Model).

## Problem

Code LLMs write and explain code statically but do not track what happens at runtime: which line runs next and what each variable holds. The recipe tries to add that execution awareness to a small thinking model, with ground truth taken from actually running the code instead of from human labels.

## Data generation

Two stages, both in the notebook (`ExecutionWorldModelDataGenerator`):

1. **Magpie-style program generation.** The base model itself (bf16, flash-attention 2, batched generation with left padding, batch size 128, `temperature=0.7`, `top_p=0.9`, `max_new_tokens=512`, chat template applied) answers seed prompts. 80% of prompts come from 10 "write YOUR OWN" prompts (stats, duplicates, validation, text, dict merge, search, series, nested lists, try/except, transforms), 20% from 3 "write buggy code" prompts (off-by-one index, empty input, missing recursion base case). Each seed shows a worked example and ends with an instruction such as `Now write YOUR OWN function with different logic (not statistics). Use at least 5 variables. Must use ```python``` block.` It asks for 3x as many programs as samples needed.
2. **Filtering.** Code is pulled from the first ```` ```python ```` block (fallback: line heuristics), dedented, capped at 500 lines, then `CodeQualityFilter` rejects: fewer than 3 non-comment lines, more than 2 `print(0/1/2)`, `while True:` without `break`, `range(N)` with N > 1000, print-only loops, no operator/`append`/`return`, fewer than 2 assignments.
3. **Real execution tracing.** `ExecutionTracer` uses `sys.settrace` (not the `trace` module the README mentions), compiles the code as `<string>`, runs it with stdout/stderr suppressed, and on every `line` event records `frame.f_locals` minus dunders, classes, modules and functions. Programs that raise are dropped (so the buggy-code prompts only survive if the bug does not trigger). Traces with fewer than 2 `State:` entries are dropped.

Trace format (state is captured *before* the line runs, so the last assignment never appears):

```
<execution_trace>
Line 2: State: {}
Line 3: State: {x=5}
Line 4: State: {x=5, y=10}
</execution_trace>
```

Each GRPO row has `prompt`, `code`, `actual_trace`. The prompt template:

~~~
Analyze this code and predict its execution trace step by step:

```python
{code}
```

Provide a detailed execution trace showing variable states at each line.
~~~

Targets in config: 5000 train and 500 eval prompts. The notebook run did not generate data: it found `codelion/execution-world-model-dataset` on the Hub and loaded it, which has **298 train and 323 eval** rows.

## Base model(s)

- `Qwen/Qwen3-4B-Thinking-2507` (used for both data generation and training).

## Training settings

| Setting | Value |
|---|---|
| Method | GRPO (TRL `GRPOTrainer`), single reward function |
| Quantization | 4-bit NF4, double quant, bf16 compute (bitsandbytes), `prepare_model_for_kbit_training` |
| LoRA r / alpha / dropout | 64 / 128 / 0.05, bias none |
| Target modules | q_proj, k_proj, v_proj, o_proj, gate_proj, up_proj, down_proj |
| Trainable params | 132,120,576 (3.18%) |
| Learning rate | 2e-5, warmup_ratio 0.1, weight_decay 0.01 |
| Epochs / steps | 3 epochs, 111 optimizer steps on 298 rows |
| Batch | per-device train 1, grad accumulation 8 (effective 8); per-device eval 4 |
| Generations | num_generations 4, generation_batch_size 4, temperature 0.5, top_k 50 |
| Lengths | max_prompt_length 256, max_completion_length 1024 (`max_seq_length=32768` in the config is unused) |
| KL beta | 0.1 |
| Other | bf16, gradient_checkpointing off (also disabled on the model), eval every 100 steps, save every 500, load_best_model_at_end on eval_loss, attention flash_attention_2 |

Reward (`execution_accuracy_reward`, 0.0 to 1.0): it re-executes the code from the prompt to get the ground-truth trace, then adds up
- 0.1 for any of "execution/trace/line/state", 0.1 for `execution_trace`;
- up to 0.2 for `Line N` mentions (0.05 each);
- up to 0.2 for `State: {` mentions (0.05 each);
- 0.2 x min(predicted, actual state count) / actual state count;
- 0.2 x fraction of ground-truth variables whose exact string value appears in the best-matching predicted state.

Up to 0.6 is available for format alone, which the notebook says was added to avoid a zero loss when no completion followed the format.

## Evaluation

`ExecutionWorldModelEvaluator` runs 5 hand-written programs (arithmetic, loop accumulator, conditional, list average, function call). The prompt is passed raw (no chat template), `temperature=0.1`, `top_p=0.9`, 1024 new tokens. Per program it computes state accuracy: if the reply contains `State: {...}` blocks, the fraction of true states with at least 50% of variables matched; otherwise regexes pull `var = number`, `var is number`, `var: number` from prose and compare against the last true value of each variable. "Overall accuracy" is the share of programs with state accuracy > 0.7. No base-model baseline is run.

## Reported results

Reported, not guaranteed:

- Notebook output (cell 24), trained adapter on the **5** test programs: overall accuracy 20.00%, mean state accuracy 33.33%, std 0.365. One program scored 100% (via prose parsing).
- README table: overall accuracy 20.0% and mean state accuracy 33.3%, with "298 samples" in the "Training Data" column. The 298 is the training set size; the evaluation itself used 5 programs, not 298. Both rows are marked as work in progress.
- Sample generations in the notebook do not use the `<execution_trace>` format; they restate the prompt and reason in prose.

## Published artifacts

- Adapter: `codelion/Qwen3-4B-execution-world-model-lora`
- Dataset: `codelion/execution-world-model-dataset` (splits `train`, `eval`)

## Hardware and dependencies

- Notebook prerequisites: CUDA GPU with 24GB+ VRAM, CUDA 12+, Python 3.9+. The recorded run used an NVIDIA A40 (48GB); the notebook estimates about 75 minutes for 111 steps and about 2.1 hours to generate 15k programs.
- Packages: torch>=2.8.0, transformers>=4.46.0, peft>=0.13.0, trl, datasets>=3.0.0, accelerate>=0.34.0, bitsandbytes>=0.44.0, flash-attn, huggingface_hub, numpy, tqdm (wandb, scipy, scikit-learn, matplotlib, seaborn are installed but not needed).
- Apple silicon: does not run as written (bitsandbytes 4-bit, flash-attention 2, CUDA). The tracer and reward are pure stdlib and run anywhere.

## Running it

Script: `scripts/recipe_6_execution_world_model.py` (heavy imports load after argparse).

```bash
python3 scripts/recipe_6_execution_world_model.py --trace-demo          # stdlib check, no model
python3 scripts/recipe_6_execution_world_model.py --output-dir runs/r6  # Hub data -> GRPO -> 5-program eval
python3 scripts/recipe_6_execution_world_model.py --regenerate --data-only --num-samples 200 --num-eval-samples 50
python3 scripts/recipe_6_execution_world_model.py --eval-only --adapter codelion/Qwen3-4B-execution-world-model-lora
```

Other flags: `--max-steps`, `--epochs`, `--batch-size`, `--grad-accum`, `--lr`, `--skip-eval`, `--no-trainer-eval`, `--attn-implementation sdpa`, `--push-to-hub REPO`, `--push-dataset REPO`.

- Colab: https://colab.research.google.com/github/codelion/ellora/blob/main/Ellora_Recipe_6_Execution_World_Model_Thinking_LoRA.ipynb
- GitHub: https://github.com/codelion/ellora/blob/main/Ellora_Recipe_6_Execution_World_Model_Thinking_LoRA.ipynb

## Pitfalls

- **Untrusted code execution.** Generated programs and every prompt in the reward are `exec`ed in-process with no sandbox and no timeout. A slow or infinite loop not caught by the filter hangs data generation or training. Use a disposable machine or container.
- **Train/eval overlap in the notebook.** Train and eval generation share one checkpoint file, so the eval call resumes from the train samples. The Hub split sizes (298 train, 323 eval) fit that pattern. The script uses separate checkpoints by default; `--shared-checkpoint` reproduces the notebook.
- **Tiny evaluation.** 5 programs with sampled decoding (`do_sample=True`) gives coarse, noisy numbers; one program is 20 points of "overall accuracy".
- **Eval prompt has no chat template**, while generation-time prompts during data creation did; the model tends to continue the prompt ("Use the following format: ...").
- **Format-heavy reward.** Up to 0.6 of the reward is for keywords and patterns, so reward can rise without better state prediction. Value matches are exact `repr` string comparisons.
- **Trace semantics.** States are captured before each line runs and only for the `<string>` frames; the final assignment is never shown and function locals appear per call frame.
- **Library versions.** The notebook pins `trl>=0.11.0`, but `GRPOTrainer` and the `generation_batch_size`/`top_k` options need a much newer TRL. `push_to_hub(use_auth_token=True)` in the notebook is deprecated; the script omits it.
- **Stability notes from the notebook.** Gradient checkpointing must stay off (CUDA errors in GRPO generation) and generation temperature 0.5 was chosen to avoid NaN/inf probabilities. `per_device_eval_batch_size` must match `num_generations` (4).
- **Stale summary cell.** The notebook's closing markdown says "DPO training"; the code uses GRPO.
