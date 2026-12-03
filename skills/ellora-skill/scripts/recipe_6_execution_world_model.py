#!/usr/bin/env python3
"""Ellora Recipe 6: Execution-Aware World Model Thinking LoRA (GRPO).

Plain-Python port of Ellora_Recipe_6_Execution_World_Model_Thinking_LoRA.ipynb
from codelion/ellora (Apache-2.0):
https://github.com/codelion/ellora/blob/main/Ellora_Recipe_6_Execution_World_Model_Thinking_LoRA.ipynb

Pipeline (same as the notebook):
  1. Data: load codelion/execution-world-model-dataset from the Hub, or (with
     --regenerate) have the base model write short Python programs from
     Magpie-style seed prompts, filter them, run each one under sys.settrace
     and keep the ones that execute and give at least 2 traced states.
  2. Train: Qwen/Qwen3-4B-Thinking-2507 in 4-bit NF4 + LoRA (r=64, alpha=128)
     with TRL GRPOTrainer and a graded execution-accuracy reward (0.0 to 1.0).
  3. Eval: 5 hand-written programs; per-program state accuracy, "correct" if > 0.7.

pip requirements (notebook cell 2):
  torch>=2.8.0 transformers>=4.46.0 peft>=0.13.0 trl datasets>=3.0.0
  accelerate>=0.34.0 bitsandbytes>=0.44.0 huggingface_hub numpy tqdm
  flash-attn (pip install flash-attn --no-build-isolation)
The notebook pins trl>=0.11.0, but GRPOTrainer and the GRPOConfig options used
here (generation_batch_size, top_k) need a much newer TRL release.

Targets a CUDA GPU with 24GB+ VRAM (the notebook ran on an A40 48GB).

Examples:
  python3 recipe_6_execution_world_model.py --trace-demo          # stdlib only
  python3 recipe_6_execution_world_model.py --output-dir runs/r6  # Hub data, train, eval
  python3 recipe_6_execution_world_model.py --regenerate --data-only --num-samples 200
  python3 recipe_6_execution_world_model.py --eval-only --adapter runs/r6/final_model

WARNING: the tracer exec()s code in-process with no sandbox and no timeout.
With --regenerate that code is written by the model. Run it in a disposable
environment.
"""

import argparse
import builtins
import io
import json
import pickle
import random
import re
import sys
import time
import traceback
import types
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_MODEL = "Qwen/Qwen3-4B-Thinking-2507"
DEFAULT_DATASET = "codelion/execution-world-model-dataset"

PROMPT_TEMPLATE = (
    "Analyze this code and predict its execution trace step by step:\n\n"
    "```python\n{code}\n```\n\n"
    "Provide a detailed execution trace showing variable states at each line."
)

# --------------------------------------------------------------------------
# Execution tracing (pure stdlib, notebook cell 7)
# --------------------------------------------------------------------------


class ExecutionTracer:
    """Traces Python code execution to capture variable states and program flow."""

    def __init__(self):
        self.trace_data = []
        self.current_locals = {}
        self.call_stack = []

    def trace_function(self, frame, event, arg):
        if event == "line":
            filename = frame.f_code.co_filename
            if "<string>" in filename or "temp_code" in filename:
                lineno = frame.f_lineno
                locals_copy = dict(frame.f_locals)
                filtered_locals = {
                    k: v
                    for k, v in locals_copy.items()
                    if not k.startswith("__")
                    and not isinstance(v, (type, types.ModuleType, types.FunctionType))
                }
                self.trace_data.append(
                    {"line": lineno, "locals": filtered_locals.copy(), "event": event}
                )
        elif event == "call":
            self.call_stack.append(frame.f_code.co_name)
        elif event == "return":
            if self.call_stack:
                self.call_stack.pop()
        return self.trace_function

    def execute_and_trace(self, code: str, test_inputs: Dict[str, Any] = None) -> Dict[str, Any]:
        self.trace_data = []
        self.current_locals = {}
        self.call_stack = []
        result = {"success": False, "output": None, "error": None, "trace": [], "final_state": {}}
        try:
            global_ns = {"__builtins__": builtins}
            if test_inputs:
                global_ns.update(test_inputs)
            sys.settrace(self.trace_function)
            compiled_code = compile(code, "<string>", "exec")
            # Output is suppressed so noisy generated code cannot flood the console.
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                exec(compiled_code, global_ns)
            result["success"] = True
            result["trace"] = self.trace_data
            result["final_state"] = {
                k: v for k, v in global_ns.items() if not k.startswith("__") and k != "__builtins__"
            }
        except Exception as e:
            result["error"] = {
                "type": type(e).__name__,
                "message": str(e),
                "traceback": traceback.format_exc(),
            }
            result["trace"] = self.trace_data
        finally:
            sys.settrace(None)
        return result

    def format_trace_for_training(self, trace_result: Dict[str, Any]) -> str:
        if not trace_result["success"] and not trace_result["trace"]:
            return f"<execution_error>{trace_result['error']['message']}</execution_error>"
        lines = ["<execution_trace>"]
        for step in trace_result["trace"]:
            state = step["locals"]
            if state:
                state_str = ", ".join(f"{k}={repr(v)}" for k, v in state.items())
                lines.append(f"Line {step['line']}: State: {{{state_str}}}")
            else:
                lines.append(f"Line {step['line']}: State: {{}}")
        if trace_result["error"]:
            lines.append(f"Error: {trace_result['error']['message']}")
        lines.append("</execution_trace>")
        return "\n".join(lines)


# --------------------------------------------------------------------------
# Code quality filter (pure stdlib, notebook cell 8)
# --------------------------------------------------------------------------


class CodeQualityFilter:
    @staticmethod
    def is_valid_code(code: str) -> tuple:
        if not code or not code.strip():
            return False, "Empty code"
        lines = [l for l in code.split("\n") if l.strip() and not l.strip().startswith("#")]
        if len(lines) < 3:
            return False, f"Too simple: only {len(lines)} lines"
        constant_prints = code.count("print(0)") + code.count("print(1)") + code.count("print(2)")
        if constant_prints > 2:
            return False, f"Too many constant prints: {constant_prints}"
        if "while True:" in code and "break" not in code:
            return False, "Potential infinite loop"
        for match in re.findall(r"range\((\d+)\)", code):
            if int(match) > 1000:
                return False, f"Too many iterations: range({match})"
        if re.search(r"for .* in .*:\s*print\([^)]*\)\s*$", code, re.MULTILINE):
            return False, "Loop that only prints"
        ops = ["+", "-", "*", "/", "==", "!=", "append", "return", ".extend", ".update"]
        if not any(op in code for op in ops):
            return False, "No meaningful operations"
        assignment_count = code.count("=")
        comparison_count = code.count("==") + code.count("!=") + code.count("<=") + code.count(">=")
        actual_assignments = assignment_count - comparison_count
        if actual_assignments < 2:
            return False, f"Too few assignments: {actual_assignments}"
        return True, "Passed quality checks"


# Magpie-style seed prompts, verbatim from the notebook (80% CODE, 20% DEBUG).
CODE_PROMPTS = [
    """Write a Python function in a ```python``` code block. Example:

```python
def calculate_stats(numbers):
    total = sum(numbers)
    count = len(numbers)
    mean = total / count
    minimum = min(numbers)
    maximum = max(numbers)
    return {'mean': mean, 'min': minimum, 'max': maximum}

result = calculate_stats([1, 2, 3, 4, 5])
```

Now write YOUR OWN function with different logic (not statistics). Use at least 5 variables. Must use ```python``` block.""",
    """Write Python code in a ```python``` block to process data:

```python
def find_duplicates(items):
    seen = set()
    duplicates = []
    for item in items:
        if item in seen:
            if item not in duplicates:
                duplicates.append(item)
        else:
            seen.add(item)
    return duplicates

result = find_duplicates([1, 2, 3, 2, 4, 3, 5])
```

Create YOUR version processing lists or data differently. Must use ```python``` block.""",
    """Write a validation function in a ```python``` block:

```python
def validate_input(value):
    min_val = 0
    max_val = 100
    is_valid = min_val <= value <= max_val
    if is_valid:
        status = "accepted"
        error_msg = None
    else:
        status = "rejected"
        error_msg = "Out of range"
    return {'status': status, 'error': error_msg, 'value': value}

output = validate_input(42)
```

Write YOUR validation logic with different rules. Must use ```python``` block.""",
    """Write string processing code in a ```python``` block:

```python
def analyze_text(text):
    char_count = len(text)
    word_list = text.split()
    word_count = len(word_list)
    first_word = word_list[0] if word_list else ""
    last_word = word_list[-1] if word_list else ""
    return {'chars': char_count, 'words': word_count, 'first': first_word, 'last': last_word}

result = analyze_text("Hello world from Python")
```

Create YOUR text analysis with different operations. Must use ```python``` block.""",
    """Write dictionary processing code in a ```python``` block:

```python
def merge_data(dict1, dict2):
    result = {}
    for key in dict1:
        result[key] = dict1[key]
    for key in dict2:
        if key in result:
            result[key] = result[key] + dict2[key]
        else:
            result[key] = dict2[key]
    return result

merged = merge_data({'a': 1, 'b': 2}, {'b': 3, 'c': 4})
```

Write YOUR dictionary operations with different logic. Must use ```python``` block.""",
    """Write a search function in a ```python``` block:

```python
def find_in_list(items, target):
    position = -1
    found = False
    attempts = 0
    for i in range(len(items)):
        attempts += 1
        if items[i] == target:
            position = i
            found = True
            break
    return {'found': found, 'position': position, 'attempts': attempts}

result = find_in_list([10, 20, 30, 40], 30)
```

Create YOUR search algorithm. Must use ```python``` block.""",
    """Write mathematical code in a ```python``` block:

```python
def calculate_series(n):
    total = 0
    current = 1
    for i in range(n):
        total = total + current
        current = current * 2
    average = total / n
    return {'total': total, 'average': average, 'final': current}

result = calculate_series(5)
```

Write YOUR math calculations with different formula. Must use ```python``` block.""",
    """Write list processing code in a ```python``` block:

```python
def process_nested(nested_list):
    flat = []
    count = 0
    for sublist in nested_list:
        for item in sublist:
            flat.append(item)
            count += 1
    total = sum(flat)
    return {'flat': flat, 'count': count, 'sum': total}

result = process_nested([[1, 2], [3, 4], [5, 6]])
```

Write YOUR list processing logic. Must use ```python``` block.""",
    """Write error handling code in a ```python``` block:

```python
def safe_operation(a, b):
    result = None
    error = None
    status = ""
    try:
        result = a / b
        status = "success"
    except ZeroDivisionError:
        error = "Division by zero"
        status = "error"
    return {'result': result, 'status': status, 'error': error}

output = safe_operation(10, 2)
```

Write YOUR error handling code. Must use ```python``` block.""",
    """Write data transformation code in a ```python``` block:

```python
def transform_data(numbers):
    doubled = []
    evens = []
    for num in numbers:
        doubled.append(num * 2)
        if num % 2 == 0:
            evens.append(num)
    total_doubled = sum(doubled)
    return {'doubled': doubled, 'evens': evens, 'sum': total_doubled}

result = transform_data([1, 2, 3, 4, 5])
```

Write YOUR data transformation. Must use ```python``` block.""",
]

DEBUG_PROMPTS = [
    """Write Python code with a bug in a ```python``` block:

```python
def access_list(items):
    last_index = len(items)  # Bug: should be len(items) - 1
    last_item = items[last_index]  # IndexError!
    return last_item

result = access_list([1, 2, 3])
```

Create YOUR buggy code. Must use ```python``` block.""",
    """Write code that fails on empty input in a ```python``` block:

```python
def get_first(data):
    first = data[0]  # Bug: no check for empty list!
    result = first * 2
    return result

output = get_first([1, 2, 3])
```

Create YOUR code with edge case bug. Must use ```python``` block.""",
    """Write recursive code in a ```python``` block:

```python
def factorial(n):
    # Bug: missing base case!
    result = n * factorial(n - 1)
    return result

value = factorial(5)
```

Create YOUR recursive function. Must use ```python``` block.""",
]


def fix_indentation(code: str) -> str:
    if not code.strip():
        return code
    lines = code.split("\n")
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return ""
    min_indent = min((len(l) - len(l.lstrip()) for l in lines if l.strip()), default=None)
    if min_indent is None:
        return code
    return "\n".join(l[min_indent:] if l.strip() else "" for l in lines)


def extract_code_from_response(response: str) -> Optional[str]:
    matches = re.findall(r"```python\s*\n(.*?)\n```", response, re.DOTALL)
    if matches:
        return fix_indentation(matches[0].strip())
    # Fallback: line-by-line extraction
    code_lines = []
    in_code = False
    code_starters = ("def ", "class ", "import ", "from ", "@")
    for line in response.split("\n"):
        stripped = line.strip()
        if not stripped and not in_code:
            continue
        if stripped.startswith(code_starters):
            in_code = True
            code_lines.append(line)
        elif in_code:
            is_code_line = (
                line.startswith((" ", "\t"))
                or stripped.startswith(("return", "if ", "else:", "elif ", "for ", "while ",
                                        "try:", "except", "finally:", "with ", "assert"))
                or "=" in stripped
                or stripped.endswith(":")
                or not stripped
                or stripped.startswith(("#", '"""', "'''"))
            )
            if stripped and not is_code_line:
                if len(stripped.split()) > 3 and not stripped.startswith(code_starters):
                    break
            code_lines.append(line)
    if code_lines:
        code = fix_indentation("\n".join(code_lines))
        if any(s in code for s in code_starters):
            return code
    return None


# --------------------------------------------------------------------------
# Model-based generation (notebook cells 8-9)
# --------------------------------------------------------------------------


class MagpieCodeGenerator:
    """Batched transformers generation with the base model (notebook's OptimizedThinkingMagpieGenerator)."""

    def __init__(self, args):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.torch = torch
        self.args = args
        print(f"Loading generator model: {args.model}")
        self.tokenizer = AutoTokenizer.from_pretrained(args.model)
        self.tokenizer.pad_token = self.tokenizer.eos_token
        self.tokenizer.padding_side = "left"
        self.model = AutoModelForCausalLM.from_pretrained(
            args.model,
            torch_dtype=torch.bfloat16,
            device_map="auto",
            attn_implementation=args.attn_implementation,
        )
        self.model.eval()
        self.quality_filter = CodeQualityFilter()

    def generate_batch(self, prompts: List[str], max_new_tokens: int) -> List[str]:
        formatted = [
            self.tokenizer.apply_chat_template(
                [{"role": "user", "content": p}], tokenize=False, add_generation_prompt=True
            )
            for p in prompts
        ]
        inputs = self.tokenizer(
            formatted, return_tensors="pt", padding=True, truncation=True, max_length=4096
        ).to(self.model.device)
        with self.torch.no_grad():
            outputs = self.model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                temperature=0.7,
                top_p=0.9,
                do_sample=True,
                pad_token_id=self.tokenizer.eos_token_id,
                use_cache=True,
                num_beams=1,
            )
        responses = []
        for i, output in enumerate(outputs):
            input_len = inputs.input_ids[i].shape[0]
            responses.append(self.tokenizer.decode(output[input_len:], skip_special_tokens=True).strip())
        return responses

    def generate_code_scenarios(self, num_samples: int, batch_size: int) -> List[Dict[str, str]]:
        from tqdm import tqdm

        scenarios, rejected, reasons = [], 0, {}
        all_prompts = [
            random.choice(CODE_PROMPTS) if random.random() < 0.8 else random.choice(DEBUG_PROMPTS)
            for _ in range(num_samples)
        ]
        num_batches = (len(all_prompts) + batch_size - 1) // batch_size
        for i in tqdm(range(num_batches), desc="Generating code scenarios (batched)"):
            batch_prompts = all_prompts[i * batch_size:(i + 1) * batch_size]
            try:
                responses = self.generate_batch(batch_prompts, self.args.max_new_tokens_code)
                for prompt, response in zip(batch_prompts, responses):
                    code = extract_code_from_response(response)
                    if not code:
                        reason = "No code extracted"
                    elif len(code.split("\n")) > self.args.max_code_length:
                        reason = "Too long"
                    else:
                        ok, reason = self.quality_filter.is_valid_code(code)
                        if ok:
                            scenarios.append({"prompt": prompt, "response": response, "code": code})
                            continue
                    rejected += 1
                    reasons[reason] = reasons.get(reason, 0) + 1
                if (i + 1) % 10 == 0 and self.torch.cuda.is_available():
                    self.torch.cuda.empty_cache()
            except Exception as e:
                print(f"Error in batch {i}: {e}")
        total = max(len(all_prompts), 1)
        print(f"Code quality: attempts={len(all_prompts)} accepted={len(scenarios)} "
              f"({len(scenarios) / total * 100:.1f}%) rejected={rejected}")
        for reason, count in sorted(reasons.items(), key=lambda x: x[1], reverse=True)[:5]:
            print(f"   - {reason}: {count}")
        return scenarios


def build_grpo_samples(generator: MagpieCodeGenerator, num_samples: int, checkpoint_file: Path,
                       batch_size: int) -> List[Dict[str, Any]]:
    """Notebook's ExecutionWorldModelDataGenerator.generate_training_dataset (with pickle checkpointing)."""
    from tqdm import tqdm

    tracer = ExecutionTracer()
    checkpoint_file.parent.mkdir(parents=True, exist_ok=True)
    grpo_samples, execution_errors, successful_traces, scenarios, start = [], 0, [], [], 0

    def save(processed, **extra):
        with open(checkpoint_file, "wb") as f:
            pickle.dump({"grpo_samples": grpo_samples, "execution_errors": execution_errors,
                         "successful_traces": successful_traces, "scenarios": scenarios,
                         "scenarios_processed": processed, "timestamp": time.time(), **extra}, f)

    if checkpoint_file.exists():
        try:
            with open(checkpoint_file, "rb") as f:
                ck = pickle.load(f)
            grpo_samples = ck["grpo_samples"]
            execution_errors = ck["execution_errors"]
            successful_traces = ck["successful_traces"]
            scenarios = ck.get("scenarios", [])
            start = ck.get("scenarios_processed", 0)
            print(f"Resumed {len(grpo_samples)}/{num_samples} samples from {checkpoint_file}")
            if len(grpo_samples) >= num_samples:
                return grpo_samples[:num_samples]
        except Exception as e:
            print(f"Failed to load checkpoint ({e}); starting from scratch")
            grpo_samples, execution_errors, successful_traces, scenarios, start = [], 0, [], [], 0

    if not scenarios or start >= len(scenarios):
        # Notebook generates 3x as many programs as needed samples.
        scenarios = generator.generate_code_scenarios(num_samples * 3, batch_size=batch_size)
        start = 0
        save(0)

    for idx, scenario in enumerate(tqdm(scenarios[start:], desc="Tracing", initial=start,
                                        total=len(scenarios))):
        try:
            code = scenario["code"]
            exec_result = tracer.execute_and_trace(code)
            if not exec_result["success"]:
                execution_errors += 1
                continue
            actual_trace = tracer.format_trace_for_training(exec_result)
            complexity = len(re.findall(r"State: \{([^}]*)\}", actual_trace))
            if complexity < 2:
                continue
            successful_traces.append(complexity)
            grpo_samples.append({
                "prompt": PROMPT_TEMPLATE.format(code=code),
                "code": code,
                "actual_trace": actual_trace,
            })
            if len(grpo_samples) % 100 == 0:
                save(start + idx + 1)
            if len(grpo_samples) >= num_samples:
                break
        except Exception as e:
            print(f"Error creating sample: {e}")
    save(len(scenarios), completed=True)
    print(f"Valid prompts: {len(grpo_samples)}, execution errors rejected: {execution_errors}")
    if successful_traces:
        print(f"Trace states per sample: mean={sum(successful_traces) / len(successful_traces):.1f} "
              f"min={min(successful_traces)} max={max(successful_traces)}")
    return grpo_samples


def get_dataset(args):
    from datasets import Dataset, DatasetDict, load_dataset

    if not args.regenerate:
        print(f"Loading dataset from Hub: {args.hub_dataset}")
        ds = load_dataset(args.hub_dataset)
        return DatasetDict({"train": ds["train"], "eval": ds["eval"]})

    generator = MagpieCodeGenerator(args)
    ck_dir = Path(args.checkpoint_dir) / "grpo_samples"
    # The notebook used ONE checkpoint file for both calls, so the eval split
    # resumed from (and therefore contained) the train samples. Separate files
    # here keep the splits disjoint; pass --shared-checkpoint to reproduce it.
    train_ck = ck_dir / "grpo_samples_checkpoint.pkl"
    eval_ck = train_ck if args.shared_checkpoint else ck_dir / "grpo_samples_eval_checkpoint.pkl"
    train = build_grpo_samples(generator, args.num_samples, train_ck, args.gen_batch_size)
    evals = build_grpo_samples(generator, args.num_eval_samples, eval_ck, args.gen_batch_size)
    del generator.model, generator
    import gc

    gc.collect()
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except ImportError:
        pass
    ds = DatasetDict({"train": Dataset.from_list(train), "eval": Dataset.from_list(evals)})
    local = Path(args.output_dir) / "execution_world_model_dataset"
    ds.save_to_disk(str(local))
    print(f"Saved dataset to {local} (train={len(train)}, eval={len(evals)})")
    if args.push_dataset:
        ds.push_to_hub(args.push_dataset, private=False,
                       commit_message="Upload execution world model training dataset")
        print(f"Pushed dataset to {args.push_dataset}")
    return ds


# --------------------------------------------------------------------------
# Reward (notebook cell 19)
# --------------------------------------------------------------------------


def _parse_state(state_str: str) -> Dict[str, str]:
    vars_dict = {}
    if not state_str.strip():
        return vars_dict
    for pair in state_str.split(","):
        if "=" in pair:
            key, val = pair.split("=", 1)
            vars_dict[key.strip()] = val.strip()
    return vars_dict


def execution_accuracy_reward(prompts, completions, **kwargs):
    """Graded reward in [0, 1]: keywords (0.2), 'Line N' mentions (0.2), 'State: {' mentions (0.2),
    state-count ratio vs. ground truth (0.2), per-variable value matches (0.2)."""
    tracer = ExecutionTracer()
    num_completions, num_prompts = len(completions), len(prompts)
    if num_completions > num_prompts:
        n = num_completions // num_prompts
        prompts = [p for p in prompts for _ in range(n)]
    rewards = []
    for prompt, completion in zip(prompts, completions):
        try:
            m = re.search(r"```python\s*\n(.*?)\n```", prompt, re.DOTALL)
            if not m:
                rewards.append(0.0)
                continue
            exec_result = tracer.execute_and_trace(m.group(1))
            if not exec_result["success"]:
                rewards.append(0.0)
                continue
            actual_trace = tracer.format_trace_for_training(exec_result)
            reward = 0.0
            low = completion.lower()
            if any(kw in low for kw in ["execution", "trace", "line", "state"]):
                reward += 0.1
            if "<execution_trace>" in completion or "execution_trace" in low:
                reward += 0.1
            line_mentions = len(re.findall(r"[Ll]ine\s+\d+", completion))
            if line_mentions > 0:
                reward += min(0.2, 0.05 * line_mentions)
            state_mentions = len(re.findall(r"[Ss]tate:\s*\{", completion))
            if state_mentions > 0:
                reward += min(0.2, 0.05 * state_mentions)
            pred_states = re.findall(r"State:\s*\{([^}]*)\}", completion)
            actual_states = re.findall(r"State:\s*\{([^}]*)\}", actual_trace)
            if pred_states and actual_states:
                reward += 0.2 * min(len(pred_states), len(actual_states)) / max(len(actual_states), 1)
                total_matches = total_variables = 0
                for actual_state in actual_states:
                    actual_vars = _parse_state(actual_state)
                    total_variables += len(actual_vars)
                    best = 0
                    for pred_state in pred_states:
                        pv = _parse_state(pred_state)
                        best = max(best, sum(1 for k, v in actual_vars.items() if pv.get(k) == v))
                    total_matches += best
                if total_variables > 0:
                    reward += 0.2 * total_matches / total_variables
            rewards.append(min(reward, 1.0))
        except Exception:
            rewards.append(0.0)
    while len(rewards) < num_completions:
        rewards.append(0.0)
    return rewards


# --------------------------------------------------------------------------
# Evaluation (notebook cells 22-24)
# --------------------------------------------------------------------------

TEST_CASES = [
    {"name": "Simple arithmetic", "code": "x = 10\ny = x * 2\nz = x + y\nresult = z - 5"},
    {"name": "Loop with accumulator",
     "code": "total = 0\nfor i in range(5):\n    total += i\nfinal_result = total * 2"},
    {"name": "Conditional logic",
     "code": "x = 15\nif x > 10:\n    result = x * 2\nelse:\n    result = x + 5\nfinal = result + 1"},
    {"name": "List processing",
     "code": "numbers = [1, 2, 3, 4, 5]\ntotal = 0\nfor num in numbers:\n    total += num\n"
             "average = total / len(numbers)"},
    {"name": "Function with return",
     "code": "def calculate(a, b):\n    return a * b + 10\n\nresult = calculate(3, 4)\nfinal = result + 5"},
]


def extract_variables_from_text(text: str) -> dict:
    variables = {}
    skip = ("line", "step")
    for var, val in re.findall(r"([a-zA-Z_]\w*)\s*=\s*[^=\n]*=\s*(-?\d+(?:\.\d+)?)", text):
        if var.lower() not in skip:
            variables[var] = val
    for pattern, flags in [
        (r"([a-zA-Z_]\w*)\s*=\s*(-?\d+(?:\.\d+)?)(?:\s|,|\.|;|$)", 0),
        (r"([a-zA-Z_]\w*)\s+(?:becomes|is)\s+(-?\d+(?:\.\d+)?)", re.IGNORECASE),
        (r"([a-zA-Z_]\w*):\s*(-?\d+(?:\.\d+)?)", 0),
    ]:
        for var, val in re.findall(pattern, text, flags):
            if var.lower() not in skip and var not in variables:
                variables[var] = val
    return variables


def states_match(actual_state: str, predicted_state: str) -> bool:
    actual_vars = re.findall(r"(\w+)=([^,]+)", actual_state)
    predicted_vars = re.findall(r"(\w+)=([^,]+)", predicted_state)
    matches = 0
    for var, val in actual_vars:
        for p_var, p_val in predicted_vars:
            if var == p_var and val.strip() == p_val.strip():
                matches += 1
                break
    return matches >= len(actual_vars) * 0.5


def calculate_trace_accuracy(predicted: str, actual: str) -> float:
    if not predicted or not actual:
        return 0.0
    predicted_states = re.findall(r"State: \{([^}]*)\}", predicted)
    actual_states = re.findall(r"State: \{([^}]*)\}", actual)
    if not actual_states:
        return 0.5
    if predicted_states:
        correct = sum(1 for a in actual_states if any(states_match(a, p) for p in predicted_states))
        return correct / len(actual_states)
    pred_vars = extract_variables_from_text(predicted)
    actual_vars = {}
    for state in actual_states:
        for var, val in re.findall(r"(\w+)=([^,}]+)", state):
            actual_vars[var] = val.strip().strip("'\"")
    if not actual_vars:
        return 0.0
    correct = sum(1 for v, e in actual_vars.items()
                  if v in pred_vars and str(pred_vars[v]).strip().strip("'\"") == e)
    return correct / len(actual_vars)


def evaluate(model, tokenizer, max_new_tokens: int = 1024) -> Dict[str, float]:
    import numpy as np
    import torch
    from tqdm import tqdm

    tracer = ExecutionTracer()
    accs, correct = [], 0
    for case in tqdm(TEST_CASES, desc="Evaluating execution prediction"):
        actual = tracer.format_trace_for_training(tracer.execute_and_trace(case["code"]))
        # Raw prompt, no chat template, as in the notebook.
        prompt = PROMPT_TEMPLATE.format(code=case["code"])
        inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=2048).to(model.device)
        with torch.no_grad():
            out = model.generate(**inputs, max_new_tokens=max_new_tokens, temperature=0.1, top_p=0.9,
                                 do_sample=True, pad_token_id=tokenizer.eos_token_id)
        pred = tokenizer.decode(out[0][len(inputs.input_ids[0]):], skip_special_tokens=True).strip()
        acc = calculate_trace_accuracy(pred, actual)
        accs.append(acc)
        correct += acc > 0.7
        print(f"  {case['name']}: state accuracy {acc:.2%}")
    results = {
        "accuracy": correct / max(len(TEST_CASES), 1),
        "mean_state_accuracy": float(np.mean(accs)),
        "std_state_accuracy": float(np.std(accs)),
        "total_cases": len(TEST_CASES),
    }
    print(f"Overall Accuracy: {results['accuracy']:.2%}")
    print(f"Mean State Accuracy: {results['mean_state_accuracy']:.2%}")
    print(f"Standard Deviation: {results['std_state_accuracy']:.3f}")
    return results


# --------------------------------------------------------------------------
# Model loading and training (notebook cells 15-20, 26)
# --------------------------------------------------------------------------


def load_quantized_model(args):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    bnb_config = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                    bnb_4bit_compute_dtype=torch.bfloat16,
                                    bnb_4bit_use_double_quant=True)
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "right"
    model = AutoModelForCausalLM.from_pretrained(
        args.model, quantization_config=bnb_config, device_map="auto", torch_dtype=torch.bfloat16,
        attn_implementation=args.attn_implementation, trust_remote_code=True)
    return model, tokenizer


def train(args, ds):
    import torch
    from peft import LoraConfig, TaskType, get_peft_model, prepare_model_for_kbit_training
    from trl import GRPOConfig, GRPOTrainer

    model, tokenizer = load_quantized_model(args)
    model = prepare_model_for_kbit_training(model)
    peft_config = LoraConfig(
        task_type=TaskType.CAUSAL_LM, r=64, lora_alpha=128, lora_dropout=0.05, bias="none",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])
    model = get_peft_model(model, peft_config)
    # Notebook: prepare_model_for_kbit_training turns gradient checkpointing on,
    # which caused CUDA errors during GRPO generation, so it is switched off.
    model.config.use_cache = True
    if hasattr(model, "gradient_checkpointing_disable"):
        model.gradient_checkpointing_disable()
    model.print_trainable_parameters()

    train_ds, eval_ds = ds["train"], ds["eval"]
    if args.num_samples and len(train_ds) > args.num_samples and not args.regenerate:
        train_ds = train_ds.select(range(args.num_samples))
    use_eval = not args.no_trainer_eval
    training_args = GRPOConfig(
        output_dir=args.output_dir,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=4,  # must match num_generations for GRPO eval
        gradient_accumulation_steps=args.grad_accum,
        num_train_epochs=args.epochs,
        max_steps=args.max_steps if args.max_steps else -1,
        learning_rate=args.lr,
        warmup_ratio=0.1,
        weight_decay=0.01,
        num_generations=4,
        generation_batch_size=4,
        max_prompt_length=256,
        max_completion_length=1024,
        temperature=0.5,
        top_k=50,
        beta=0.1,
        bf16=True,
        gradient_checkpointing=False,
        dataloader_drop_last=True,
        logging_steps=10,
        eval_steps=100,
        save_steps=500,
        eval_strategy="steps" if use_eval else "no",
        save_strategy="steps",
        load_best_model_at_end=use_eval,
        metric_for_best_model="eval_loss" if use_eval else None,
        greater_is_better=False,
        report_to="none",
        remove_unused_columns=True,
    )
    trainer = GRPOTrainer(model=model, reward_funcs=[execution_accuracy_reward], args=training_args,
                          train_dataset=train_ds, eval_dataset=eval_ds if use_eval else None,
                          processing_class=tokenizer)
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    trainer.train()
    return trainer.model, tokenizer, len(train_ds)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", default=DEFAULT_MODEL, help="base model (default: %(default)s)")
    p.add_argument("--output-dir", default="./results/recipe_6_execution_world_model")
    p.add_argument("--hub-dataset", default=DEFAULT_DATASET,
                   help="Hub dataset with train/eval splits used unless --regenerate")
    p.add_argument("--regenerate", action="store_true",
                   help="generate and trace new programs with the base model instead of loading the Hub dataset")
    p.add_argument("--data-only", action="store_true", help="stop after building/saving the dataset")
    p.add_argument("--trace-demo", action="store_true",
                   help="run the stdlib tracer and reward on a tiny program; no model, no packages")
    p.add_argument("--num-samples", type=int, default=5000,
                   help="train prompts to generate with --regenerate; otherwise caps the Hub train split")
    p.add_argument("--num-eval-samples", type=int, default=500)
    p.add_argument("--gen-batch-size", type=int, default=128, help="generation batch size for --regenerate")
    p.add_argument("--max-new-tokens-code", type=int, default=512)
    p.add_argument("--max-code-length", type=int, default=500, help="max program lines")
    p.add_argument("--checkpoint-dir", default="./checkpoints")
    p.add_argument("--shared-checkpoint", action="store_true",
                   help="reuse one checkpoint for train and eval like the notebook (eval then overlaps train)")
    p.add_argument("--epochs", type=float, default=3)
    p.add_argument("--max-steps", type=int, default=0, help="override epochs when > 0")
    p.add_argument("--batch-size", type=int, default=1, help="per-device train batch size")
    p.add_argument("--grad-accum", type=int, default=8)
    p.add_argument("--lr", type=float, default=2e-5)
    p.add_argument("--no-trainer-eval", action="store_true",
                   help="disable the in-training eval_loss pass on the eval split")
    p.add_argument("--attn-implementation", default="flash_attention_2",
                   help="flash_attention_2 (notebook), sdpa or eager")
    p.add_argument("--skip-eval", action="store_true", help="skip the 5-program evaluation after training")
    p.add_argument("--eval-only", action="store_true", help="evaluate --adapter (or the bare base model)")
    p.add_argument("--adapter", default=None, help="LoRA adapter path or Hub id for --eval-only")
    p.add_argument("--push-to-hub", metavar="REPO", default=None, help="push the adapter to this Hub repo")
    p.add_argument("--push-dataset", metavar="REPO", default=None,
                   help="push a regenerated dataset to this Hub dataset repo")
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()

    random.seed(args.seed)

    if args.trace_demo:
        tracer = ExecutionTracer()
        code = "x = 5\ny = x * 2\nz = x + y"
        trace = tracer.format_trace_for_training(tracer.execute_and_trace(code))
        print(trace)
        prompt = PROMPT_TEMPLATE.format(code=code)
        perfect = "<execution_trace>\nLine 1: State: {}\nLine 2: State: {x=5}\nLine 3: State: {x=5, y=10}\n</execution_trace>"
        print("reward(perfect, empty):", execution_accuracy_reward([prompt], [perfect, "no idea"]))
        print("trace accuracy(perfect):", calculate_trace_accuracy(perfect, trace))
        return

    from transformers import set_seed

    set_seed(args.seed)
    Path(args.output_dir).mkdir(parents=True, exist_ok=True)

    if args.eval_only:
        model, tokenizer = load_quantized_model(args)
        if args.adapter:
            from peft import PeftModel

            model = PeftModel.from_pretrained(model, args.adapter)
        model.eval()
        results = evaluate(model, tokenizer)
        print(json.dumps(results, indent=2))
        return

    ds = get_dataset(args)
    print(f"Train: {len(ds['train'])}  Eval: {len(ds['eval'])}")
    if args.data_only:
        return

    model, tokenizer, n_train = train(args, ds)
    results = None if args.skip_eval else evaluate(model, tokenizer)

    final_dir = Path(args.output_dir) / "final_model"
    final_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(final_dir)
    tokenizer.save_pretrained(final_dir)
    with open(final_dir / "training_info.json", "w") as f:
        json.dump({"model_name": args.model, "lora_r": 64, "lora_alpha": 128, "training_samples": n_train,
                   "evaluation_results": results,
                   "training_args": {"num_train_epochs": args.epochs, "learning_rate": args.lr,
                                     "batch_size": args.batch_size,
                                     "gradient_accumulation_steps": args.grad_accum}}, f, indent=2)
    print(f"Saved adapter to {final_dir}")
    if args.push_to_hub:
        model.push_to_hub(args.push_to_hub, private=False)
        tokenizer.push_to_hub(args.push_to_hub)
        print(f"Pushed adapter to https://huggingface.co/{args.push_to_hub}")


if __name__ == "__main__":
    main()
