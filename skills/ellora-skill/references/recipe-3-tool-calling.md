# Recipe 3: Tool calling LoRA from real tool execution

Train a LoRA adapter on traces of code-exploration tools (list, search, read files) that were actually executed on a sample codebase, formatted as OpenAI-style tool calls.

## Problem

Small instruct models do not reliably call tools in a useful order when asked to explore or debug a codebase. The recipe builds tool-call sequences whose results come from running the tools on real files, then fine-tunes a LoRA adapter on them so the model learns to start with listing and searching before reading.

## Data generation

No external dataset and no teacher model. The notebook calls this "Magpie", but scenarios are not sampled from the model: they are picked from hard-coded lists.

1. **Codebase.** `SampleCodebaseGenerator` writes two small projects: `flask-user-app` (app.py, models.py, utils.py with a planted "Bug:" comment, test_app.py, requirements.txt, README.md) and `node-api-server` (Express app, utils, dataProcessor, Jest tests). Only the first one (the Flask app) is used as the tool root.
2. **Tools.** `SafeToolExecutor` implements `list_directory`, `search_files(query, path, file_types, regex)`, `read_file`, `read_multiple_files(paths)`, `get_file_info`, `create_file`, `edit_file`. Safety mode is on, so the two write tools always return an error. Reads are limited to files under 100 KB with code/text extensions and at most 10 files per call. Schemas are OpenAI function format, for example:
   `{"type": "function", "function": {"name": "read_file", "description": "Read the complete contents of a single file", "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}}`
3. **Scenario.** A random category out of 8 (`code_exploration`, `bug_hunting`, `feature_addition`, `refactoring`, `optimization`, `documentation`, `testing`, `security_audit`). The first four have 5 fixed prompts each (for example "There's a bug where users can't log in, help me find the issue"); the other four produce `"Help me analyze and work with this {category} task in the codebase"`.
4. **Template mapping.** Trigger words in the prompt pick one of 4 tool templates (exploration, bug hunting, feature addition, refactoring; default exploration). Each template is a fixed sequence of 4 or 5 calls with placeholders (`{key_terms}`, `{main_file}`, `{related_files}`) filled from keywords in the prompt and from files found by earlier calls.
5. **Real execution and filtering.** Each call runs on the codebase. A sequence is kept if it has 3 to 10 calls, at least 80% succeed (no top-level `error` key), it uses at least 2 distinct tools, and some result contains file content or search results.
6. **Format.** `messages` = user prompt, one assistant message with all `tool_calls`, one `tool` message per result (JSON), and a canned assistant summary chosen from 3 fixed sentences. Plus the de-duplicated `tools` list.

Targets: 1000 train and 200 eval samples. The notebook run loaded the previously published dataset from the Hub (1000 / 200) instead of regenerating.

For training, each sample is flattened to plain text, not a chat template: `Available tools:` with name and description lines, `User: ...`, a fixed `Assistant: I'll help you with that. Let me use some tools to analyze the codebase.`, one `Tool call: name({json args})` line per call, and `Tool result:` lines that are short summaries such as `Found 3 matching files` or `Read file with 42 lines` (file contents are not in the training text).

## Base model(s)

- `meta-llama/Llama-3.2-1B-Instruct` (gated on Hugging Face), loaded in 4-bit NF4 for training and evaluation.

## Training settings

| Setting | Value |
|---|---|
| Method | LoRA SFT with a hand-written PyTorch loop (not `Trainer`), loss on all tokens (labels = input_ids) |
| LoRA r / alpha / dropout | 64 / 128 / 0.1, bias none |
| Target modules | q, k, v, o, gate, up, down projections (45.1M trainable, 3.52%) |
| Optimizer | AdamW, lr 1e-5, weight decay 0.01, no scheduler or warmup (`warmup_ratio` 0.1 is in the config but unused) |
| Gradient clipping | 1.0 |
| Batch | 1, gradient accumulation 8 |
| Epochs | 2 (2000 micro-batches, 250 optimizer updates) |
| Max length | 2048 tokens (truncation) |
| Quantization | bitsandbytes NF4, double quant, FP16 compute, eager attention |
| Logging / eval | train loss every 25 micro-batches, eval loss on the first 50 eval samples every 100 |

## Evaluation

`comprehensive_tool_calling_evaluation` runs 5 fixed scenarios (Flask authentication, API error handling, input validation, database models, test coverage). For each one:

1. Prompt with a plain text tool list and `User request: ...` followed by `Let me analyze this step by step using the available tools:` (a different format from the training text). Sample 512 tokens at temperature 0.3, repetition penalty 1.1.
2. Parse tool calls with keyword and regex heuristics: if the text mentions, for example, "list directory" or "search for", the parser calls that tool, filling arguments from regexes or defaults (`"."`, `"main"`, `["models.py", "utils.py"]`). JSON-looking objects with a tool name are also executed.
3. Execute each parsed call on the Flask sample app. A scenario counts as successful if at least 70% of its calls returned no top-level error.

Metrics: sequence success rate (successful scenarios / 5), "tool call accuracy" (the same number), average tools per sequence, tool usage counts. There is no base model comparison.

## Reported results

As reported in the notebook (NVIDIA L4, 24 GB):

- Training loss fell from 1.50 (step 100) to about 0.02; eval loss from 1.38 to 0.0145 at step 2000.
- Evaluation: 4 of 5 scenarios successful (80.0% sequence success rate), 4.0 tools per sequence. Each scenario used the same four tools: `list_directory`, `search_files`, `read_multiple_files`, `get_file_info` (5 uses each).
- In the failed scenario the model asked `read_multiple_files` for 13 paths, mostly a non-existent `write_part.py`, which exceeds the 10-file limit.

The README row "80% success rate on complex tasks" is this 4/5 result. No base model numbers were measured, so the notebook does not show how much of the 80% the adapter adds.

## Published artifacts

- Adapter: `codelion/Llama-3.2-1B-Instruct-tool-calling-lora`
- Dataset: `codelion/Llama-3.2-1B-Instruct-magpie-tool-calling` (train 1000, validation 200)

## Hardware and dependencies

`transformers>=4.36`, `peft>=0.7`, `bitsandbytes>=0.41`, `accelerate>=0.24`, `datasets`, `torch>=2.0`, `numpy`, `tqdm`, `huggingface_hub` (the notebook also installs matplotlib, seaborn, scipy, scikit-learn and gitpython, which the training path does not need). The notebook ran on one L4 (24 GB) and used about 3.7 GB after loading. Training and evaluation need an NVIDIA GPU because of bitsandbytes 4-bit loading; this does not run on Apple silicon as written. Data generation is plain Python file I/O and runs anywhere (`--generate-only`).

## Running it

```bash
# full notebook settings: generate 1000/200 samples on the sample Flask app, train 2 epochs, evaluate
python scripts/recipe_3_tool_calling.py --output-dir ./tool_calling_lora

# reuse the published dataset instead of generating
python scripts/recipe_3_tool_calling.py --use-hub-dataset --output-dir ./tool_calling_lora

# data only, on your own repository (read-only tools), no GPU needed
python scripts/recipe_3_tool_calling.py --repo-path /path/to/repo --num-samples 300 \
    --num-eval-samples 50 --generate-only --output-dir ./tc_data

# short training run, then evaluate a saved adapter
python scripts/recipe_3_tool_calling.py --num-samples 200 --max-steps 400 --output-dir ./tc_small
python scripts/recipe_3_tool_calling.py --eval-only --adapter ./tc_small --output-dir ./tc_small
```

Outputs: `data/train.json`, `data/eval.json`, adapter files, `training_metrics.json`, `evaluation_results.json`. Nothing is pushed unless `--push-to-hub REPO` or `--push-dataset REPO` is given.

- Colab: https://colab.research.google.com/github/codelion/ellora/blob/main/Ellora_Recipe_3_Enhanced_Tool_Calling_and_Code_Understanding.ipynb
- GitHub: https://github.com/codelion/ellora/blob/main/Ellora_Recipe_3_Enhanced_Tool_Calling_and_Code_Understanding.ipynb

## Pitfalls

- **Very low diversity.** There are 24 distinct scenario strings and tool execution is deterministic, so 1000 samples repeat about 24 conversations; train and eval contain the same ones. A local `--generate-only` run of 200 samples produced 24 unique conversations. The near-zero eval loss reflects memorization. For real use, add many more scenarios (or generate them with a model) and several codebases.
- **Lenient success metric.** `read_multiple_files` only reports a top-level error when more than 10 paths are requested; missing files are errors nested inside the result and still count as success (the notebook's first example read a non-existent `views.py` and scored 100%). Parser defaults such as `list_directory(".")` and `get_file_info(".")` always succeed. Read the logged tool calls, not just the rate.
- **Template bugs leak into data.** Placeholders without a rule (`{test_files}`, `{error_keywords}`, `{all_related_files}`) become the first keyword, for example `read_multiple_files({"paths": "user"})`, which iterates over the characters of the string. The model learns these calls.
- **Train and eval formats differ.** Training text uses `User:` / `Tool call: name(args)` lines; the eval prompt uses `User request:` and free text parsed by keywords. The adapter does not learn to emit OpenAI JSON tool calls despite the dataset storing them.
- Tool results in the training text are one-line summaries, so the model never sees file contents and cannot learn to reason about what it read.
- `global_step` counts micro-batches: `eval_steps` 100 is every 12.5 optimizer updates.
- Evaluation samples at temperature 0.3, so results vary between runs; 5 scenarios is a small sample.
- The base model is gated: accept the Llama 3.2 license and log in before training.
