#!/usr/bin/env python3
"""Ellora recipe 4: progressive long-context (repository) LoRA with vLLM + Unsloth.

Extracted from Ellora_Recipe_4_Repository_Context_LoRA.ipynb in codelion/ellora
(Apache-2.0):
https://github.com/codelion/ellora/blob/main/Ellora_Recipe_4_Repository_Context_LoRA.ipynb

What it does (same logic as the notebook):
  1. Shallow-clones open source repositories (the first --repos-per-stage of a
     curated list, which are all small Python repos) or uses --repo-path.
  2. For each stage length (default 32K, 128K, 512K, 2M tokens) builds one
     repository context per repo: overview + summaries at 32K, key files at
     128K, largest source files at 512K, every non-binary file at 2M.
  3. Fills question templates per stage and asks the base model itself, served
     by vLLM with max_model_len 32768, to answer from a copy of the context cut
     to 28K tokens. The training text keeps the full stage context.
  4. Trains one Unsloth QLoRA adapter (r=64, alpha=128, rsLoRA, also training
     embed_tokens and lm_head) stage by stage on a cumulative dataset, with
     max_seq_length equal to the stage length, and reports train/eval loss per stage.

Requirements (Linux + NVIDIA CUDA GPU; vLLM, Unsloth, bitsandbytes and
flash-attention do not run on Apple silicon). The notebook run used an
H100 80GB with unsloth 2025.7.5, transformers 4.53.2, vllm 0.9.2, torch 2.7.0:
  pip install unsloth vllm "transformers>=4.36.0" "datasets>=3.14.0" trl peft \
      bitsandbytes accelerate gitpython numpy tqdm huggingface_hub

The SFTTrainer call passes tokenizer=, dataset_text_field=, max_seq_length= and
packing= directly (older TRL signature, as in the notebook). Newer TRL releases
moved these into SFTConfig; pin versions close to the ones above if it fails.

Changes from the notebook: plots and interactive login() are removed; stages,
sizes and paths are command-line options; the repository collection loop that
re-collected the same repos is replaced by one collection call (the notebook
only used the first --repos-per-stage repos anyway); --max-steps (optional)
caps optimizer steps per stage; Hub pushes are opt-in.
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import random
import re
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Configuration (cell "Configuration" in the notebook). main() overrides keys
# from the command line.
CONFIG = {
    # Model settings
    "model_name": "Qwen/Qwen2.5-Coder-0.5B-Instruct",
    "cache_dir": "./models",

    # Progressive context stages (32K -> 2M)
    "progressive_stages": [
        32_000,      # Stage 1: File-level understanding (base model context)
        128_000,     # Stage 2: Multi-file understanding (4x)
        512_000,     # Stage 3: Large repository understanding (16x)
        2_000_000,   # Stage 4: Massive repository understanding
    ],

    # Final target context length (Unsloth applies RoPE scaling to reach it)
    "max_seq_length": 2_000_000,

    # LoRA configuration (single adapter for all stages)
    "lora_r": 64,
    "lora_alpha": 128,
    "lora_dropout": 0,         # 0 is faster with Unsloth
    "lora_target_modules": [
        "q_proj", "k_proj", "v_proj", "o_proj",
        "gate_proj", "up_proj", "down_proj",
        "embed_tokens", "lm_head"
    ],

    # Data generation
    "repos_per_stage": 5,      # Repositories to process per stage
    "tasks_per_repo": 20,      # Tasks to generate per repository
    "max_repos_to_clone": 20,  # Total repositories to clone

    # Training settings
    "batch_size": 1,
    "gradient_accumulation_steps": 4,
    "learning_rate": 2e-4,
    "num_epochs_per_stage": 1,
    "warmup_steps": 10,
    "weight_decay": 0.01,
    "max_steps": -1,           # script addition: optional cap per stage

    # Unsloth optimizations
    "use_gradient_checkpointing": "unsloth",
    "use_rslora": True,
    "use_flash_attention": True,
    "load_in_4bit": True,      # QLoRA
    "dtype": None,             # Auto-detect (bf16 on H100)

    # Generation settings
    "generation_temperature": 0.7,
    "generation_max_tokens": 1024,
}

# Heavy dependencies are bound lazily so that `--help` works without them.
torch = None
np = None
git = None
LLM = None
SamplingParams = None
AutoTokenizer = None
Dataset = None


def _import_unsloth():
    """Unsloth must be imported before transformers/trl to patch them."""
    import unsloth  # noqa: F401


def _import_data_deps():
    global torch, np, git, AutoTokenizer, Dataset, LLM, SamplingParams
    import numpy as _np
    import torch as _torch
    import git as _git  # gitpython
    from transformers import AutoTokenizer as _AutoTokenizer
    from datasets import Dataset as _Dataset
    np, torch, git, AutoTokenizer, Dataset = _np, _torch, _git, _AutoTokenizer, _Dataset
    try:
        from vllm import LLM as _LLM, SamplingParams as _SamplingParams
        LLM, SamplingParams = _LLM, _SamplingParams
        print("vLLM imported successfully for fast data generation")
    except ImportError:
        print("vLLM not available: task generation will return no tasks")


def _seed_everything(seed: int = 42):
    random.seed(seed)
    if np is not None:
        np.random.seed(seed)
    if torch is not None:
        torch.manual_seed(seed)


def check_memory():
    """Check and display current GPU memory usage."""
    if torch is not None and torch.cuda.is_available():
        allocated = torch.cuda.memory_allocated() / 1e9
        reserved = torch.cuda.memory_reserved() / 1e9
        total = torch.cuda.get_device_properties(0).total_memory / 1e9
        print(f"GPU memory: allocated {allocated:.2f} GB, reserved {reserved:.2f} GB, total {total:.2f} GB")
        return allocated, total - allocated
    return 0, 0


# ---------------------------------------------------------------------------
# Repository collection (notebook cell 12)
# ---------------------------------------------------------------------------
class OpenSourceRepoCollector:
    """Collect and manage open source repositories for training."""
    
    def __init__(self, config: dict, base_dir: str = "./repositories"):
        self.config = config
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(exist_ok=True)
        
        # Curated list of high-quality repositories organized by size
        self.curated_repos = {
            "small": [  # Smaller repositories suitable for initial stages
                # Python
                "pallets/flask",
                "psf/requests", 
                "kennethreitz/requests-html",
                "pallets/click",
                "jazzband/pip-tools",
                
                # JavaScript/TypeScript
                "expressjs/express",
                "lodash/lodash",
                "axios/axios",
                "cheeriojs/cheerio",
                "node-fetch/node-fetch",
                
                # Java
                "google/gson",
                "square/okhttp",
                "greenrobot/EventBus",
            ],
            "medium": [  # Medium-sized repositories for intermediate stages
                # Python
                "django/django",
                "scikit-learn/scikit-learn",
                "fastapi/fastapi",
                "pandas-dev/pandas",
                
                # JavaScript/TypeScript  
                "facebook/react",
                "vuejs/vue",
                "nestjs/nest",
                "reduxjs/redux",
                
                # Java
                "spring-projects/spring-boot",
                "elastic/elasticsearch",
            ],
            "large": [  # Large repositories for advanced stages
                # Python
                "pytorch/pytorch",
                "tensorflow/tensorflow",
                "home-assistant/core",
                
                # JavaScript/TypeScript
                "microsoft/vscode",
                "nodejs/node",
                
                # Mixed
                "kubernetes/kubernetes",
                "apache/spark",
            ]
        }
        
        # Combine all repos
        self.all_curated_repos = (
            self.curated_repos["small"] + 
            self.curated_repos["medium"] + 
            self.curated_repos["large"]
        )
        
        self.cloned_repos = []
    
    def estimate_repo_size(self, repo_url: str) -> Optional[int]:
        """Estimate repository size in tokens based on files."""
        try:
            # Use GitHub API to get repo info (simplified version)
            # In production, use proper GitHub API with authentication
            return random.randint(10_000, 2_000_000)  # Placeholder
        except Exception as e:
            print(f"Error estimating repo size: {e}")
            return None
    
    def clone_repository(self, repo_url: str) -> Optional[Path]:
        """Clone a repository from GitHub."""
        repo_name = repo_url.split('/')[-1]
        org_name = repo_url.split('/')[-2]
        repo_path = self.base_dir / f"{org_name}_{repo_name}"
        
        if repo_path.exists():
            print(f"Repository already exists: {repo_path}")
            return repo_path
        
        try:
            print(f"Cloning {repo_url}...")
            git_url = f"https://github.com/{repo_url}.git"
            
            # Clone with depth 1 to save space and time
            git.Repo.clone_from(
                git_url, 
                repo_path,
                depth=1,
                single_branch=True
            )
            
            print(f"Successfully cloned: {repo_name}")
            return repo_path
            
        except Exception as e:
            print(f"Error cloning {repo_url}: {e}")
            return None
    
    def collect_repos_for_stage(self, stage_idx: int = None) -> List[Dict[str, Any]]:
        """Collect repositories for training - uses all curated repos."""
        repos = []
        
        # Use all curated repos regardless of stage
        target_repos = self.all_curated_repos
        
        # Clone repos up to the configured limit
        for repo_url in target_repos[:self.config["repos_per_stage"]]:
            if len(self.cloned_repos) >= self.config["max_repos_to_clone"]:
                break
                
            repo_path = self.clone_repository(repo_url)
            if repo_path:
                repo_info = {
                    "url": repo_url,
                    "path": repo_path,
                    "language": self.detect_primary_language(repo_path),
                    "size_estimate": self.estimate_repo_size(repo_url)
                }
                repos.append(repo_info)
                self.cloned_repos.append(repo_info)
        
        return repos
    
    def detect_primary_language(self, repo_path: Path) -> str:
        """Detect the primary programming language of a repository."""
        language_extensions = {
            ".py": "python",
            ".js": "javascript", 
            ".ts": "typescript",
            ".java": "java",
            ".cpp": "cpp",
            ".c": "c",
            ".go": "go",
            ".rs": "rust"
        }
        
        file_counts = defaultdict(int)
        
        for file_path in repo_path.rglob("*"):
            if file_path.is_file():
                ext = file_path.suffix.lower()
                if ext in language_extensions:
                    file_counts[language_extensions[ext]] += 1
        
        if file_counts:
            return max(file_counts, key=file_counts.get)
        return "unknown"
    
    def get_all_collected_repos(self) -> List[Dict[str, Any]]:
        """Get all collected repositories."""
        return self.cloned_repos


# ---------------------------------------------------------------------------
# Repository preprocessing utilities (notebook cell 14)
# ---------------------------------------------------------------------------
class RepositoryPreprocessor:
    """Preprocess repositories into hierarchical context representations."""
    
    def __init__(self, tokenizer):
        self.tokenizer = tokenizer
        self.file_extensions = {
            ".py", ".js", ".ts", ".java", ".cpp", ".c", ".go", ".rs",
            ".jsx", ".tsx", ".vue", ".kt", ".swift", ".rb", ".php",
            ".cs", ".scala", ".r", ".m", ".h", ".hpp", ".cc"
        }
        self.doc_extensions = {".md", ".txt", ".rst", ".adoc"}
        self.config_extensions = {".json", ".yaml", ".yml", ".toml", ".ini", ".cfg"}
        
    def count_tokens(self, text: str) -> int:
        """Count tokens in text."""
        return len(self.tokenizer.encode(text, add_special_tokens=False))
    
    def create_level1_overview(self, repo_path: Path) -> Dict[str, Any]:
        """Level 1: Repository overview and file-level understanding."""
        print(f"Creating repository overview for {repo_path.name}...")
        
        context_parts = []
        
        # 1. Repository header
        context_parts.append(f"# Repository: {repo_path.name}\n")
        
        # 2. Directory structure (tree view)
        tree_structure = self.generate_tree_structure(repo_path, max_depth=4)
        context_parts.append("## Directory Structure\n```\n" + tree_structure + "\n```\n")
        
        # 3. File summaries
        context_parts.append("## File Summaries\n")
        file_summaries = self.generate_file_summaries(repo_path, max_files=200)
        context_parts.extend(file_summaries)
        
        # 4. Dependencies and configuration
        context_parts.append("\n## Dependencies\n")
        deps = self.extract_dependencies(repo_path)
        context_parts.append(deps)
        
        # 5. README content if available
        readme_path = self.find_readme(repo_path)
        if readme_path:
            context_parts.append("\n## README\n")
            readme_content = readme_path.read_text(errors='ignore')[:5000]  # Limit README size
            context_parts.append(readme_content)
        
        # Combine and return
        full_context = "\n".join(context_parts)
        return {"context": full_context, "tokens": self.count_tokens(full_context), "truncated": False}
    
    def generate_tree_structure(self, repo_path: Path, max_depth: int = 4) -> str:
        """Generate a tree structure of the repository."""
        tree_lines = []
        
        def add_tree_level(path: Path, prefix: str = "", depth: int = 0):
            if depth > max_depth:
                return
                
            try:
                items = sorted(path.iterdir(), key=lambda x: (not x.is_dir(), x.name))
                
                for i, item in enumerate(items):
                    if item.name.startswith('.') or item.name in ['__pycache__', 'node_modules', 'dist', 'build']:
                        continue
                        
                    is_last = i == len(items) - 1
                    current_prefix = "└── " if is_last else "├── "
                    next_prefix = "    " if is_last else "│   "
                    
                    if item.is_dir():
                        tree_lines.append(f"{prefix}{current_prefix}{item.name}/")
                        add_tree_level(item, prefix + next_prefix, depth + 1)
                    else:
                        size = item.stat().st_size
                        size_str = f" ({size:,} bytes)" if size < 1024 else f" ({size/1024:.1f} KB)"
                        tree_lines.append(f"{prefix}{current_prefix}{item.name}{size_str}")
                        
            except PermissionError:
                pass
        
        tree_lines.append(repo_path.name + "/")
        add_tree_level(repo_path, "", 0)
        return "\n".join(tree_lines[:500])  # Limit tree size
    
    def generate_file_summaries(self, repo_path: Path, max_files: int = 200) -> List[str]:
        """Generate summaries for important files."""
        summaries = []
        files_processed = 0
        
        for file_path in repo_path.rglob("*"):
            if files_processed >= max_files:
                break
                
            if file_path.is_file() and file_path.suffix in self.file_extensions:
                try:
                    content = file_path.read_text(errors='ignore')
                    lines = content.split('\n')
                    
                    # Extract key information
                    rel_path = file_path.relative_to(repo_path)
                    summary = f"\n### {rel_path}\n"
                    
                    # Add file stats
                    summary += f"- Lines: {len(lines)}\n"
                    summary += f"- Size: {len(content):,} bytes\n"
                    
                    # Extract classes and functions (simplified)
                    if file_path.suffix == '.py':
                        classes = [line.strip() for line in lines if line.strip().startswith('class ')]
                        functions = [line.strip() for line in lines if line.strip().startswith('def ')]
                        
                        if classes:
                            summary += f"- Classes: {len(classes)} ({', '.join(c.split()[1].split('(')[0] for c in classes[:5])})\n"
                        if functions:
                            summary += f"- Functions: {len(functions)} ({', '.join(f.split()[1].split('(')[0] for f in functions[:5])})\n"
                    
                    summaries.append(summary)
                    files_processed += 1
                    
                except Exception:
                    pass
        
        return summaries
    
    def extract_dependencies(self, repo_path: Path) -> str:
        """Extract project dependencies."""
        deps_info = []
        
        # Python dependencies
        for deps_file in ['requirements.txt', 'setup.py', 'pyproject.toml', 'Pipfile']:
            deps_path = repo_path / deps_file
            if deps_path.exists():
                deps_info.append(f"\n### {deps_file}\n")
                content = deps_path.read_text(errors='ignore')[:2000]
                deps_info.append(f"```\n{content}\n```\n")
        
        # JavaScript/Node dependencies
        package_json = repo_path / 'package.json'
        if package_json.exists():
            deps_info.append("\n### package.json\n")
            content = package_json.read_text(errors='ignore')
            deps_info.append(f"```json\n{content}\n```\n")
        
        # Java dependencies
        for deps_file in ['pom.xml', 'build.gradle']:
            deps_path = repo_path / deps_file
            if deps_path.exists():
                deps_info.append(f"\n### {deps_file}\n")
                content = deps_path.read_text(errors='ignore')[:2000]
                deps_info.append(f"```\n{content}\n```\n")
        
        return "\n".join(deps_info) if deps_info else "No dependency files found."
    
    def find_readme(self, repo_path: Path) -> Optional[Path]:
        """Find README file in repository."""
        for readme_name in ['README.md', 'README.rst', 'README.txt', 'README']:
            readme_path = repo_path / readme_name
            if readme_path.exists():
                return readme_path
        return None
    
    def identify_important_files(self, repo_path: Path) -> List[Path]:
        """Identify the most important files in the repository."""
        important_files = []
        
        # Entry points and main files
        entry_points = ['main.py', 'app.py', 'index.js', 'index.ts', 'Main.java', 'server.js']
        for entry in entry_points:
            for path in repo_path.rglob(entry):
                important_files.append(path)
        
        # Configuration files
        config_files = ['config.py', 'settings.py', 'config.js', 'config.json']
        for config in config_files:
            for path in repo_path.rglob(config):
                important_files.append(path)
        
        # Core modules (heuristic: files with many imports)
        all_source_files = list(repo_path.rglob("*.py")) + list(repo_path.rglob("*.js"))
        
        # Sort by size (larger files often more important)
        all_source_files.sort(key=lambda p: p.stat().st_size, reverse=True)
        
        # Add top files by size
        important_files.extend(all_source_files[:50])
        
        # Remove duplicates while preserving order
        seen = set()
        unique_files = []
        for f in important_files:
            if f not in seen:
                seen.add(f)
                unique_files.append(f)
        
        return unique_files[:100]  # Limit to top 100 files
    
    def analyze_cross_file_relationships(self, repo_path: Path, files: List[Path]) -> str:
        """Analyze relationships between files."""
        relationships = []
        
        # Simple import analysis
        import_graph = defaultdict(set)
        
        for file_path in files[:20]:  # Analyze top 20 files
            try:
                content = file_path.read_text(errors='ignore')
                
                # Python imports
                if file_path.suffix == '.py':
                    import_lines = [line for line in content.split('\n') 
                                  if line.strip().startswith(('import ', 'from '))]
                    for line in import_lines[:10]:
                        relationships.append(f"- {file_path.name}: {line.strip()}")
                
                # JavaScript imports
                elif file_path.suffix in ['.js', '.ts']:
                    import_lines = [line for line in content.split('\n')
                                  if 'import' in line or 'require(' in line]
                    for line in import_lines[:10]:
                        relationships.append(f"- {file_path.name}: {line.strip()}")
                        
            except Exception:
                pass
        
        return "\n".join(relationships[:100]) if relationships else "No cross-file relationships detected."
    
    def create_compressed_overview(self, repo_path: Path) -> str:
        """Create a compressed overview."""
        overview_parts = [
            f"## Repository Overview\n",
            "### Structure Summary\n"
        ]
        
        # Count files by type
        file_counts = defaultdict(int)
        total_lines = 0
        
        for file_path in repo_path.rglob("*"):
            if file_path.is_file() and file_path.suffix:
                file_counts[file_path.suffix] += 1
                if file_path.suffix in self.file_extensions:
                    try:
                        lines = len(file_path.read_text(errors='ignore').split('\n'))
                        total_lines += lines
                    except:
                        pass
        
        overview_parts.append(f"- Total files: {sum(file_counts.values())}")
        overview_parts.append(f"- Total lines of code: {total_lines:,}")
        overview_parts.append("\n### File distribution:")
        
        for ext, count in sorted(file_counts.items(), key=lambda x: x[1], reverse=True)[:10]:
            overview_parts.append(f"- {ext}: {count} files")
        
        return "\n".join(overview_parts)
    
    def generate_architecture_analysis(self, repo_path: Path) -> str:
        """Generate architecture analysis for the repository."""
        analysis = [
            "### Architecture Patterns\n",
            self.detect_architecture_patterns(repo_path),
            "\n### Code Organization\n",
            self.analyze_code_organization(repo_path)
        ]
        
        return "\n".join(analysis)
    
    def detect_architecture_patterns(self, repo_path: Path) -> str:
        """Detect common architecture patterns."""
        patterns = []
        
        # Check for MVC pattern
        if (repo_path / "models").exists() and (repo_path / "views").exists():
            patterns.append("- MVC (Model-View-Controller) pattern detected")
        
        # Check for microservices
        if (repo_path / "services").exists() or (repo_path / "microservices").exists():
            patterns.append("- Microservices architecture detected")
        
        # Check for API structure
        if (repo_path / "api").exists() or (repo_path / "routes").exists():
            patterns.append("- REST API structure detected")
        
        # Check for test structure
        if (repo_path / "tests").exists() or (repo_path / "test").exists():
            patterns.append("- Test suite structure detected")
        
        return "\n".join(patterns) if patterns else "- No specific architecture patterns detected"
    
    def analyze_code_organization(self, repo_path: Path) -> str:
        """Analyze how code is organized in the repository."""
        org_info = []
        
        # Check for module structure
        py_init_files = list(repo_path.rglob("__init__.py"))
        if py_init_files:
            org_info.append(f"- Python package structure: {len(py_init_files)} packages")
        
        # Check for source/lib directories
        common_dirs = ["src", "lib", "app", "core", "components", "modules"]
        found_dirs = [d for d in common_dirs if (repo_path / d).exists()]
        if found_dirs:
            org_info.append(f"- Main code directories: {', '.join(found_dirs)}")
        
        return "\n".join(org_info) if org_info else "- Standard file organization"
    
    def truncate_to_token_limit(self, text: str, max_tokens: int) -> Dict[str, Any]:
        """Truncate text to fit within token limit."""
        current_tokens = self.count_tokens(text)
        
        if current_tokens <= max_tokens:
            return {
                "context": text,
                "tokens": current_tokens,
                "truncated": False
            }
        
        # Binary search for the right truncation point
        left, right = 0, len(text)
        
        while left < right:
            mid = (left + right + 1) // 2
            if self.count_tokens(text[:mid]) <= max_tokens:
                left = mid
            else:
                right = mid - 1
        
        return {
            "context": text[:left] + "\n\n[Content truncated to fit token limit]",
            "tokens": self.count_tokens(text[:left]),
            "truncated": True
        }


# ---------------------------------------------------------------------------
# Stage-specific context builders (notebook cell 15)
# ---------------------------------------------------------------------------
class ProgressiveRepositoryPreprocessor:
    """Preprocess repositories for progressive context training."""
    
    def __init__(self, tokenizer):
        self.tokenizer = tokenizer
        self.preprocessor = RepositoryPreprocessor(tokenizer)
        
    def create_progressive_context(self, repo_path: Path, target_length: int, stage_idx: int) -> Dict[str, Any]:
        """Create context appropriate for the progressive stage."""
        
        print(f"  Creating {target_length//1000}K context for stage {stage_idx + 1}...")
        
        # Map target lengths to preprocessor methods
        if target_length <= 32_000:
            # Stage 1: File-level understanding
            return self._create_file_level_context(repo_path, target_length)
        elif target_length <= 128_000:
            # Stage 2: Multi-file understanding  
            return self._create_multi_file_context(repo_path, target_length)
        elif target_length <= 512_000:
            # Stage 3: Large repository understanding
            return self._create_large_repo_context(repo_path, target_length)
        else:
            # Stage 4: Massive repository understanding (2M)
            return self._create_massive_repo_context(repo_path, target_length)
    
    def _create_file_level_context(self, repo_path: Path, max_tokens: int) -> Dict[str, Any]:
        """Stage 1: Basic file-level understanding (32K)."""
        # Use existing Level 1 logic
        return self.preprocessor.create_level1_overview(repo_path)
    
    def _create_multi_file_context(self, repo_path: Path, max_tokens: int) -> Dict[str, Any]:
        """Stage 2: Multi-file repository understanding (128K)."""
        context_parts = []
        
        # 1. Repository overview
        context_parts.append(f"# Repository: {repo_path.name} (128K Context)\n")
        
        # 2. Enhanced directory structure
        tree = self.preprocessor.generate_tree_structure(repo_path, max_depth=5)
        context_parts.append("## Complete Directory Structure\n```\n" + tree + "\n```\n")
        
        # 3. Key files with content - USE MORE CONTENT
        context_parts.append("\n## Key Source Files\n")
        important_files = self.preprocessor.identify_important_files(repo_path)[:50]  # Increased from 30
        
        for file_path in important_files:
            if self.preprocessor.count_tokens("\n".join(context_parts)) > max_tokens * 0.9:  # Use 90% of available space
                break
            
            try:
                content = file_path.read_text(errors='ignore')
                # Increased file size limit for better context
                if len(content) > 25000:  # Increased from 10000
                    content = content[:25000] + "\n[... file content truncated, but full content available in repository ...]"
                
                context_parts.append(f"\n### {file_path.relative_to(repo_path)}\n")
                context_parts.append("```" + file_path.suffix[1:] + "\n")
                context_parts.append(content)
                context_parts.append("\n```\n")
            except Exception as e:
                print(f"    Warning: Could not read {file_path}: {e}")
        
        # 4. Cross-file analysis
        context_parts.append("\n## Cross-File Analysis\n")
        analysis = self.preprocessor.analyze_cross_file_relationships(repo_path, important_files[:30])  # Increased from 20
        context_parts.append(analysis)
        
        full_context = "\n".join(context_parts)
        return self.preprocessor.truncate_to_token_limit(full_context, max_tokens)
    
    def _create_large_repo_context(self, repo_path: Path, max_tokens: int) -> Dict[str, Any]:
        """Stage 3: Large repository understanding (512K)."""
        context_parts = []
        
        # 1. Comprehensive overview
        context_parts.append(f"# Complete Repository: {repo_path.name} (512K Context)\n")
        overview = self.preprocessor.create_compressed_overview(repo_path)
        context_parts.append(overview)
        
        # 2. More significant files (90% of tokens for content)
        context_parts.append("\n## Complete Source Code\n")
        all_files = []
        
        # Get all source files
        for file_path in repo_path.rglob("*"):
            if file_path.is_file() and file_path.suffix in self.preprocessor.file_extensions:
                all_files.append(file_path)
        
        # Sort by importance (size as proxy)
        all_files.sort(key=lambda p: p.stat().st_size, reverse=True)
        
        # Use much more of the available token space for file content
        target_content_tokens = int(max_tokens * 0.85)  # Use 85% for file content
        
        for file_path in all_files[:200]:  # Increased from 100
            if self.preprocessor.count_tokens("\n".join(context_parts)) > target_content_tokens:
                break
            
            try:
                content = file_path.read_text(errors='ignore')
                context_parts.append(f"\n### {file_path.relative_to(repo_path)}\n")
                context_parts.append("```" + file_path.suffix[1:] + "\n")
                context_parts.append(content)
                context_parts.append("\n```\n")
            except Exception:
                pass
        
        # 3. Detailed architecture analysis
        context_parts.append("\n## Detailed Architecture Analysis\n")
        analysis = self.preprocessor.generate_architecture_analysis(repo_path)
        context_parts.append(analysis)
        
        # 4. Complete dependency graph
        context_parts.append("\n## Complete Dependency Analysis\n")
        deps = self._analyze_all_dependencies(repo_path)
        context_parts.append(deps)
        
        full_context = "\n".join(context_parts)
        return self.preprocessor.truncate_to_token_limit(full_context, max_tokens)
    
    def _create_massive_repo_context(self, repo_path: Path, max_tokens: int) -> Dict[str, Any]:
        """Stage 4: Massive repository understanding (2M) - INCLUDE EVERYTHING."""
        context_parts = []
        
        # 1. Ultra-comprehensive header
        context_parts.append(f"# Complete Repository Analysis: {repo_path.name} (2M Context)\n")
        context_parts.append("This context includes the ENTIRE repository with all files, documentation, tests, and configurations.\n")
        
        # 2. Complete file tree (no truncation)
        context_parts.append("\n## Complete File Tree\n```")
        full_tree = self._generate_complete_tree(repo_path)
        context_parts.append(full_tree)
        context_parts.append("```\n")
        
        # 3. EVERY single file up to token limit
        context_parts.append("\n## Complete Repository Contents\n")
        
        all_files = []
        for file_path in repo_path.rglob("*"):
            if file_path.is_file():
                # Include everything except binary files
                if not self._is_binary_file(file_path):
                    all_files.append(file_path)
        
        # Sort for consistent ordering
        all_files.sort(key=lambda p: str(p.relative_to(repo_path)))
        
        files_included = 0
        target_content_tokens = int(max_tokens * 0.95)  # Use 95% of available space
        
        for file_path in all_files:
            current_tokens = self.preprocessor.count_tokens("\n".join(context_parts))
            if current_tokens > target_content_tokens:
                print(f"    Reached token limit at {current_tokens:,} tokens, included {files_included} files")
                break
            
            try:
                content = file_path.read_text(errors='ignore')
                rel_path = file_path.relative_to(repo_path)
                
                context_parts.append(f"\n### File: {rel_path}\n")
                
                # Determine file type for syntax highlighting
                ext = file_path.suffix[1:] if file_path.suffix else "txt"
                context_parts.append(f"```{ext}\n")
                context_parts.append(content)
                context_parts.append("\n```\n")
                
                files_included += 1
                
            except Exception as e:
                context_parts.append(f"\n### File: {rel_path}\n")
                context_parts.append(f"[Error reading file: {e}]\n")
        
        # 4. Summary statistics
        context_parts.append(f"\n## Repository Statistics\n")
        context_parts.append(f"- Total files included: {files_included}/{len(all_files)}\n")
        final_tokens = self.preprocessor.count_tokens("\n".join(context_parts))
        context_parts.append(f"- Context utilization: {final_tokens:,} tokens ({final_tokens/max_tokens*100:.1f}% of {max_tokens//1000}K limit)\n")
        
        full_context = "\n".join(context_parts)
        return {
            "context": full_context,
            "tokens": self.preprocessor.count_tokens(full_context),
            "truncated": False  # We use the full available space
        }
    
    def _generate_complete_tree(self, repo_path: Path) -> str:
        """Generate complete file tree without arbitrary limits."""
        tree_lines = []
        
        def add_tree_level(path: Path, prefix: str = ""):
            try:
                items = sorted(path.iterdir(), key=lambda x: (not x.is_dir(), x.name))
                
                for i, item in enumerate(items):
                    # Skip hidden and cache directories
                    if item.name.startswith('.') or item.name in ['__pycache__', 'node_modules']:
                        continue
                    
                    is_last = i == len(items) - 1
                    current_prefix = "└── " if is_last else "├── "
                    next_prefix = "    " if is_last else "│   "
                    
                    if item.is_dir():
                        tree_lines.append(f"{prefix}{current_prefix}{item.name}/")
                        if len(tree_lines) < 50000:  # Much higher limit
                            add_tree_level(item, prefix + next_prefix)
                    else:
                        tree_lines.append(f"{prefix}{current_prefix}{item.name}")
                        
            except PermissionError:
                pass
        
        tree_lines.append(repo_path.name + "/")
        add_tree_level(repo_path, "")
        return "\n".join(tree_lines)
    
    def _is_binary_file(self, file_path: Path) -> bool:
        """Check if a file is binary."""
        binary_extensions = {
            '.jpg', '.jpeg', '.png', '.gif', '.bmp', '.ico', '.svg',
            '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx',
            '.zip', '.tar', '.gz', '.rar', '.7z',
            '.exe', '.dll', '.so', '.dylib', '.o', '.a',
            '.mp3', '.mp4', '.avi', '.mov', '.wav',
            '.ttf', '.otf', '.woff', '.woff2',
            '.pyc', '.pyo', '.class', '.jar',
            '.db', '.sqlite', '.sqlite3'
        }
        
        return file_path.suffix.lower() in binary_extensions
    
    def _analyze_all_dependencies(self, repo_path: Path) -> str:
        """Analyze all dependencies across the repository."""
        deps_info = ["This repository uses the following dependencies:\n"]
        
        # Check various dependency files
        dep_files = {
            'requirements.txt': 'Python',
            'setup.py': 'Python',
            'pyproject.toml': 'Python',
            'package.json': 'JavaScript/Node.js',
            'pom.xml': 'Java/Maven',
            'build.gradle': 'Java/Gradle',
            'Cargo.toml': 'Rust',
            'go.mod': 'Go',
            'composer.json': 'PHP',
            'Gemfile': 'Ruby'
        }
        
        for dep_file, language in dep_files.items():
            file_path = repo_path / dep_file
            if file_path.exists():
                deps_info.append(f"\n### {language} Dependencies ({dep_file}):\n")
                try:
                    content = file_path.read_text(errors='ignore')
                    # Include full dependency file content (no arbitrary 2000 char limit)
                    deps_info.append(f"```\n{content}\n```\n")
                except Exception as e:
                    deps_info.append(f"Error reading file: {e}\n")
        
        return "\n".join(deps_info)


# ---------------------------------------------------------------------------
# Task generation with vLLM (notebook cell 17)
# ---------------------------------------------------------------------------
class VLLMTaskGenerator:
    """Generate diverse repository understanding tasks using vLLM for fast generation."""
    
    def __init__(self, model_name: str, config: dict):
        self.model_name = model_name
        self.config = config
        self.vllm_model = None
        self.tokenizer = None
        
        # Progressive context limits (leave room for question + answer)
        self.stage_context_tokens = {
            0: 28_000,    # 32K stage: use 28K for context, 4K for Q&A
            1: 28_000,    # 128K stage: still limited by vLLM, but use full 28K
            2: 28_000,    # 512K stage: same limit due to vLLM
            3: 28_000,    # 2M stage: same limit due to vLLM, but full context in training data
        }
        
        # Progressive task templates - increasing complexity by stage
        self.stage_templates = {
            0: {  # 32K - Basic understanding
                "file_location": [
                    "Where is the {feature} functionality implemented in this repository?",
                    "Which file contains the {component} logic?",
                    "What is the purpose of the {filename} file?",
                    "How is the project structured?"
                ],
                "basic_understanding": [
                    "What are the main dependencies of this project?",
                    "What programming language is primarily used?",
                    "What type of application is this?",
                    "What is the entry point of this application?"
                ]
            },
            1: {  # 128K - Multi-file understanding
                "cross_file": [
                    "How does {module1} interact with {module2}?",
                    "Trace the flow of {feature} across multiple files.",
                    "What files would be affected by changing {component}?",
                    "How are the {pattern} organized across the codebase?"
                ],
                "architecture": [
                    "Explain the overall architecture of this repository.",
                    "What design patterns are used in this codebase?",
                    "How is error handling implemented across the project?",
                    "Describe the data flow in this application."
                ]
            },
            2: {  # 512K - Deep analysis
                "comprehensive": [
                    "Analyze all uses of {pattern} throughout the entire codebase.",
                    "What would be the impact of refactoring the {component} module?",
                    "Identify all security considerations in this codebase.",
                    "How could the {feature} be extended to support {enhancement}?"
                ],
                "optimization": [
                    "What performance optimizations could be applied to this codebase?",
                    "Identify code duplication across the entire repository.",
                    "What parts of the code could benefit from better abstraction?",
                    "Analyze the test coverage and suggest improvements."
                ]
            },
            3: {  # 2M - Complete repository mastery
                "full_analysis": [
                    "Provide a complete architectural review of this repository including all components, patterns, and potential improvements.",
                    "Generate comprehensive documentation for the entire codebase including all modules, APIs, and interactions.",
                    "Perform a full security audit identifying all potential vulnerabilities and their fixes.",
                    "Create a detailed refactoring plan to modernize this entire codebase."
                ],
                "complex_tasks": [
                    "How would you implement {new_feature} given the current architecture and constraints?",
                    "Design a migration plan to move from {old_tech} to {new_tech} in this codebase.",
                    "Identify all technical debt and create a prioritized plan to address it.",
                    "Analyze the scalability of this system and propose improvements."
                ]
            }
        }
        
        # Template values for filling
        self.template_values = {
            "feature": ["authentication", "payment processing", "user management", "data export", "search"],
            "component": ["database", "API", "frontend", "backend", "middleware"],
            "filename": ["config.py", "main.js", "app.py", "index.ts", "server.go"],
            "module1": ["auth", "database", "api", "cache", "utils"],
            "module2": ["user", "session", "storage", "logger", "router"],
            "pattern": ["services", "controllers", "models", "views", "helpers"],
            "enhancement": ["multi-language support", "real-time updates", "offline mode", "batch processing"],
            "new_feature": ["GraphQL API", "WebSocket support", "microservices", "event sourcing"],
            "old_tech": ["REST API", "SQL database", "monolithic architecture", "synchronous processing"],
            "new_tech": ["GraphQL", "NoSQL", "microservices", "async/await patterns"]
        }
        
        # Create dataset name
        model_name_clean = model_name.split("/")[-1]
        self.dataset_name = f"codelion/{model_name_clean}-progressive-2M-context"
    
    def initialize_vllm(self):
        """Initialize vLLM model for fast generation - only when needed"""
        if self.vllm_model is None and LLM is not None:
            print("Initializing vLLM for fast data generation...")
            print(f"   Model: {self.model_name}")
            print(f"   Using progressive context limits up to 28K tokens")
            
            try:
                # Initialize vLLM with optimized settings
                self.vllm_model = LLM(
                    model=self.model_name,
                    tensor_parallel_size=1,
                    gpu_memory_utilization=0.7,  # Leave room for other processes
                    max_model_len=32768,  # Use base model context for generation
                    trust_remote_code=True,
                    dtype="auto"
                )
                
                # Load tokenizer
                self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
                if self.tokenizer.pad_token is None:
                    self.tokenizer.pad_token = self.tokenizer.eos_token
                
                print("vLLM model initialized successfully!")
                return True
                
            except Exception as e:
                print(f"Failed to initialize vLLM: {e}")
                print("   Falling back to slower generation method")
                return False
        return self.vllm_model is not None
    
    def cleanup_vllm(self):
        """Clean up vLLM model to free memory"""
        if self.vllm_model is not None:
            print("Cleaning up vLLM model...")
            del self.vllm_model
            self.vllm_model = None
            gc.collect()
            torch.cuda.empty_cache()
            print("vLLM cleaned up successfully!")
    
    def truncate_context_smartly(self, context: str, max_tokens: int, stage_idx: int) -> str:
        """Smart context truncation that preserves structure and uses maximum available tokens"""
        if not self.tokenizer:
            # Fallback to character-based if no tokenizer
            char_limit = max_tokens * 4  # Rough estimate: 4 chars per token
            return context[:char_limit] if len(context) > char_limit else context
        
        # Tokenize the context
        tokens = self.tokenizer.encode(context, add_special_tokens=False)
        
        if len(tokens) <= max_tokens:
            # Context fits within limit
            return context
        
        print(f"    Context too long ({len(tokens):,} tokens), truncating to {max_tokens:,} tokens")
        
        # For later stages, try to include important parts from beginning and end
        if stage_idx >= 2:  # 512K+ stages
            # Take first 70% and last 30% to preserve structure
            first_part = int(max_tokens * 0.7)
            last_part = max_tokens - first_part
            
            first_tokens = tokens[:first_part]
            last_tokens = tokens[-last_part:] if last_part > 0 else []
            
            # Combine with separator
            separator_text = "\n\n[... middle content truncated for generation, but full context used in training ...]\n\n"
            separator_tokens = self.tokenizer.encode(separator_text, add_special_tokens=False)
            
            # Adjust if separator is too long
            if len(separator_tokens) > max_tokens // 10:
                separator_text = "\n[...truncated...]\n"
                separator_tokens = self.tokenizer.encode(separator_text, add_special_tokens=False)
            
            # Combine parts
            combined_tokens = first_tokens + separator_tokens + last_tokens
            
            # Ensure we don't exceed limit
            if len(combined_tokens) > max_tokens:
                # Adjust the last part
                excess = len(combined_tokens) - max_tokens
                last_tokens = last_tokens[excess:] if excess < len(last_tokens) else []
                combined_tokens = first_tokens + separator_tokens + last_tokens
            
            return self.tokenizer.decode(combined_tokens[:max_tokens])
        else:
            # For earlier stages, just take from the beginning
            truncated_tokens = tokens[:max_tokens]
            return self.tokenizer.decode(truncated_tokens)
    
    def generate_tasks_for_stage(self, processed_repos: List[Dict], stage_idx: int, stage_length: int) -> List[Dict[str, Any]]:
        """Generate tasks appropriate for the current stage using vLLM."""
        print(f"\nGenerating tasks for Stage {stage_idx + 1} ({stage_length//1000}K)...")
        print(f"   Using {self.stage_context_tokens[stage_idx]:,} tokens for context in generation")
        
        # Initialize vLLM if not already done
        if not self.initialize_vllm():
            print("Cannot generate tasks without vLLM. Returning empty list.")
            return []
        
        all_tasks = []
        stage_task_templates = self.stage_templates.get(stage_idx, self.stage_templates[0])
        
        # Prepare all prompts for batch generation
        all_prompts = []
        prompt_metadata = []
        
        for repo_data in processed_repos:
            if not repo_data.get("processed", False):
                continue
                
            repo_url = repo_data["url"]
            full_context = repo_data["context_data"]["context"]  # Keep full context for training
            
            # Smart truncation for generation (but keep full context for training)
            generation_context = self.truncate_context_smartly(
                full_context, 
                self.stage_context_tokens[stage_idx],
                stage_idx
            )
            
            print(f"  Preparing {self.config['tasks_per_repo']} tasks for {repo_url}...")
            print(f"    Full context: {len(self.tokenizer.encode(full_context, add_special_tokens=False)):,} tokens")
            print(f"    Generation context: {len(self.tokenizer.encode(generation_context, add_special_tokens=False)):,} tokens")
            
            # Generate prompts for each category
            tasks_per_category = self.config["tasks_per_repo"] // len(stage_task_templates)
            
            for category, templates in stage_task_templates.items():
                for i in range(tasks_per_category):
                    template = templates[i % len(templates)]
                    question = self.fill_template(template)
                    
                    # Create prompt for answer generation with MAXIMUM context
                    prompt = f"""You are analyzing a code repository. Based on the following repository context, answer the question accurately and comprehensively.

Repository: {repo_url}

Context:
{generation_context}

Question: {question}

Provide a detailed answer based on the repository context:"""

                    all_prompts.append(prompt)
                    prompt_metadata.append({
                        "question": question,
                        "context": full_context,  # FULL context for training!
                        "generation_context": generation_context,
                        "repository": repo_url,
                        "stage": stage_idx,
                        "stage_length": stage_length,
                        "category": category,
                        "template": template
                    })
        
        print(f"  Generating {len(all_prompts)} tasks in batch with full context preservation...")
        
        # Generate all answers in batch with vLLM
        sampling_params = SamplingParams(
            temperature=self.config["generation_temperature"],
            max_tokens=self.config["generation_max_tokens"],
            top_p=0.9,
            repetition_penalty=1.1,
            stop=["### User:", "### System:", "<|endoftext|>"]
        )
        
        try:
            # Batch generation with vLLM - MUCH faster!
            outputs = self.vllm_model.generate(all_prompts, sampling_params)
            
            # Process results
            for output, metadata in zip(outputs, prompt_metadata):
                answer = output.outputs[0].text.strip()
                
                task = {
                    "question": metadata["question"],
                    "answer": answer,
                    "context": metadata["context"],  # FULL context for training!
                    "repository": metadata["repository"],
                    "stage": metadata["stage"],
                    "stage_length": metadata["stage_length"],
                    "category": metadata["category"],
                    "template": metadata["template"]
                }
                all_tasks.append(task)
            
            print(f"  Generated {len(all_tasks)} tasks for stage {stage_idx + 1}")
            print(f"     Using FULL context in training data (not truncated)")
            
        except Exception as e:
            print(f"  Error during batch generation: {e}")
            return []
        
        return all_tasks
    
    def fill_template(self, template: str) -> str:
        """Fill a template with random values."""
        filled = template
        
        for placeholder, values in self.template_values.items():
            if f"{{{placeholder}}}" in filled:
                value = random.choice(values)
                filled = filled.replace(f"{{{placeholder}}}", value)
        
        return filled
    
    def create_progressive_dataset(self, all_stage_tasks: Dict[int, List[Dict]]) -> Dataset:
        """Create a progressive dataset combining all stages."""
        print("\nCreating progressive training dataset...")
        
        # Combine all tasks in order (stage 1, then 2, then 3, then 4)
        combined_tasks = []
        
        for stage_length in CONFIG["progressive_stages"]:
            stage_tasks = all_stage_tasks.get(stage_length, [])
            print(f"  Adding {len(stage_tasks)} tasks from {stage_length//1000}K stage")
            combined_tasks.extend(stage_tasks)
        
        # Convert to dataset format
        dataset_records = []
        
        for task in combined_tasks:
            # Format for training with FULL context (no truncation!)
            text = f"""### System: You are a helpful coding assistant that understands large code repositories.

### User: Repository Context:
{task['context']}

Question: {task['question']}

### Assistant: {task['answer']}"""
            
            dataset_records.append({
                "text": text,
                "stage": task["stage"],
                "stage_length": task["stage_length"],
                "category": task["category"],
                "repository": task["repository"]
            })
        
        # Create HuggingFace dataset
        dataset = Dataset.from_list(dataset_records)
        
        # Split into train/eval
        train_test_split = dataset.train_test_split(test_size=0.1, seed=42)
        
        print(f"\nProgressive dataset created:")
        print(f"   Total examples: {len(dataset)}")
        print(f"   Train: {len(train_test_split['train'])}")
        print(f"   Eval: {len(train_test_split['test'])}")
        print(f"   All training examples use FULL progressive contexts!")
        
        return train_test_split


# ---------------------------------------------------------------------------
# Script entry points
# ---------------------------------------------------------------------------
def collect_repos(args) -> List[Dict[str, Any]]:
    """Local repos from --repo-path, else clone from the curated list."""
    collector = OpenSourceRepoCollector(CONFIG, base_dir=os.path.join(args.work_dir, "repositories"))
    if args.repo_path:
        repos = []
        for rp in args.repo_path:
            path = Path(rp).resolve()
            if not path.is_dir():
                sys.exit(f"--repo-path does not exist or is not a directory: {path}")
            repos.append({
                "url": path.name,
                "path": path,
                "language": collector.detect_primary_language(path),
                "size_estimate": None,
            })
        return repos
    repos = collector.collect_repos_for_stage()
    print(f"Repositories collected: {len(repos)}")
    return repos


def preprocess_repos(tokenizer, repos: List[Dict[str, Any]]) -> Dict[int, List[Dict]]:
    """Build one context per repo per stage (notebook cell 16)."""
    preprocessor = ProgressiveRepositoryPreprocessor(tokenizer)
    progressive_datasets = {}
    for stage_idx, stage_length in enumerate(CONFIG["progressive_stages"]):
        print(f"\nStage {stage_idx + 1}: {stage_length // 1000}K tokens")
        stage_data = []
        for repo_info in repos[:CONFIG["repos_per_stage"]]:
            print(f"  Processing {repo_info['url']} for {stage_length // 1000}K context...")
            try:
                context_data = preprocessor.create_progressive_context(repo_info["path"], stage_length, stage_idx)
                stage_data.append({**repo_info, "context_data": context_data, "stage": stage_idx,
                                   "stage_length": stage_length, "processed": True})
                print(f"    Tokens: {context_data['tokens']:,} (truncated: {context_data['truncated']})")
            except Exception as e:
                print(f"    Error: {e}")
                stage_data.append({**repo_info, "context_data": None, "stage": stage_idx,
                                   "stage_length": stage_length, "processed": False, "error": str(e)})
        progressive_datasets[stage_length] = stage_data
    return progressive_datasets


def generate_data(args):
    """Clone/preprocess repos, generate Q&A with vLLM, return a train/test DatasetDict."""
    _import_data_deps()
    _seed_everything(args.seed)
    task_generator = VLLMTaskGenerator(CONFIG["model_name"], CONFIG)

    if args.use_hub_dataset:
        from datasets import load_dataset
        name = args.use_hub_dataset
        print(f"Loading dataset from HF Hub: {name}")
        return load_dataset(name), task_generator.dataset_name

    tokenizer = AutoTokenizer.from_pretrained(CONFIG["model_name"], trust_remote_code=True)
    repos = collect_repos(args)
    progressive_datasets = preprocess_repos(tokenizer, repos)

    all_stage_tasks = {}
    try:
        for stage_idx, stage_length in enumerate(CONFIG["progressive_stages"]):
            stage_repos = progressive_datasets.get(stage_length, [])
            all_stage_tasks[stage_length] = task_generator.generate_tasks_for_stage(
                stage_repos, stage_idx, stage_length)
    finally:
        task_generator.cleanup_vllm()

    if not any(all_stage_tasks.values()):
        sys.exit("No tasks were generated (vLLM missing or failed). Nothing to train on.")

    dataset = task_generator.create_progressive_dataset(all_stage_tasks)
    out = os.path.join(args.work_dir, "dataset")
    dataset.save_to_disk(out)
    print(f"Saved dataset to {out}")
    if args.push_dataset:
        dataset.push_to_hub(args.push_dataset, private=False)
        print(f"Dataset pushed to https://huggingface.co/datasets/{args.push_dataset}")
    return dataset, task_generator.dataset_name


def load_model(model_or_adapter: str):
    """Load with Unsloth at the final max_seq_length (Unsloth applies RoPE scaling)."""
    from unsloth import FastLanguageModel
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=model_or_adapter,
        max_seq_length=CONFIG["max_seq_length"],
        dtype=CONFIG["dtype"],
        load_in_4bit=CONFIG["load_in_4bit"],
        device_map="auto",
        rope_scaling=None,  # Unsloth handles this automatically
        trust_remote_code=True,
        use_cache=False,  # Disable KV cache for training
        attn_implementation="flash_attention_2" if CONFIG["use_flash_attention"] else "eager",
    )
    return model, tokenizer


def make_training_args(output_dir: str):
    from transformers import TrainingArguments
    from unsloth import is_bfloat16_supported
    return TrainingArguments(
        output_dir=output_dir,
        per_device_train_batch_size=CONFIG["batch_size"],
        per_device_eval_batch_size=CONFIG["batch_size"],
        gradient_accumulation_steps=CONFIG["gradient_accumulation_steps"],
        learning_rate=CONFIG["learning_rate"],
        weight_decay=CONFIG["weight_decay"],
        warmup_steps=CONFIG["warmup_steps"],
        optim="adamw_8bit",
        fp16=not is_bfloat16_supported(),
        bf16=is_bfloat16_supported(),
        eval_strategy="steps",
        eval_steps=50,
        logging_steps=10,
        save_strategy="steps",
        save_steps=100,
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant": False},
        report_to="none",
        remove_unused_columns=True,
        ddp_find_unused_parameters=False,
        group_by_length=True,
        dataloader_num_workers=0,
        save_total_limit=2,
        load_best_model_at_end=False,
        num_train_epochs=CONFIG["num_epochs_per_stage"],
        max_steps=CONFIG["max_steps"],
    )


def make_trainer(model, tokenizer, args_obj, train_ds, eval_ds, stage_length):
    from trl import SFTTrainer
    from transformers import DataCollatorForSeq2Seq
    return SFTTrainer(
        model=model,
        args=args_obj,
        train_dataset=train_ds,
        eval_dataset=eval_ds,
        tokenizer=tokenizer,
        dataset_text_field="text",
        max_seq_length=stage_length,
        packing=True if stage_length <= 128_000 else False,  # Disable for very long contexts
        data_collator=DataCollatorForSeq2Seq(tokenizer, pad_to_multiple_of=8, padding=True),
    )


def train(args, dataset):
    """Progressive curriculum: one adapter, cumulative data, one SFT run per stage."""
    from unsloth import FastLanguageModel
    if not torch.cuda.is_available():
        sys.exit("CUDA GPU required: Unsloth, flash-attention and bitsandbytes need CUDA.")

    print(f"Loading {CONFIG['model_name']} with max_seq_length={CONFIG['max_seq_length']:,}")
    model, tokenizer = load_model(CONFIG["model_name"])
    model = FastLanguageModel.get_peft_model(
        model,
        r=CONFIG["lora_r"],
        lora_alpha=CONFIG["lora_alpha"],
        lora_dropout=CONFIG["lora_dropout"],
        target_modules=CONFIG["lora_target_modules"],
        bias="none",
        use_gradient_checkpointing=CONFIG["use_gradient_checkpointing"],
        random_state=42,
        use_rslora=CONFIG["use_rslora"],
        loftq_config=None,
    )
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())
    print(f"Trainable parameters: {trainable:,} of {total:,} ({100 * trainable / total:.2f}%)")

    metrics = {"stage_losses": {}, "stage_eval_losses": {}, "stage_times": {}, "memory_usage": {}, "total_time": 0}
    overall_start = time.time()
    cumulative = []
    for stage_idx, stage_length in enumerate(CONFIG["progressive_stages"]):
        print(f"\nStage {stage_idx + 1}/{len(CONFIG['progressive_stages'])}: {stage_length // 1000}K tokens")
        stage_start = time.time()
        check_memory()
        stage_examples = [ex for ex in dataset["train"] if ex["stage_length"] == stage_length]
        cumulative.extend(stage_examples)
        print(f"  New examples: {len(stage_examples)}  cumulative: {len(cumulative)}")
        if not cumulative:
            print("  No training examples for this stage, skipping")
            continue
        stage_train = Dataset.from_list(cumulative)
        stage_eval = Dataset.from_list([ex for ex in dataset["test"] if ex["stage_length"] <= stage_length])
        trainer = make_trainer(model, tokenizer,
                               make_training_args(os.path.join(args.work_dir, "progressive_checkpoints",
                                                               f"stage_{stage_idx + 1}")),
                               stage_train, stage_eval, stage_length)
        try:
            result = trainer.train()
            metrics["stage_losses"][stage_length] = result.metrics.get("train_loss", 0)
            metrics["stage_times"][stage_length] = time.time() - stage_start
            metrics["memory_usage"][stage_length] = torch.cuda.max_memory_allocated() / 1e9
            print(f"  Train loss: {metrics['stage_losses'][stage_length]:.4f}  "
                  f"time: {metrics['stage_times'][stage_length]:.1f}s  "
                  f"peak memory: {metrics['memory_usage'][stage_length]:.2f} GB")
            if not args.skip_eval and len(stage_eval) > 0:
                ev = trainer.evaluate()
                metrics["stage_eval_losses"][stage_length] = ev.get("eval_loss", 0)
                print(f"  Eval loss: {ev.get('eval_loss', 0):.4f}")
        except RuntimeError as e:
            if "out of memory" in str(e):
                print(f"OOM at stage {stage_idx + 1} ({stage_length // 1000}K tokens). Stopping here.")
                break
            raise
        finally:
            del trainer
            gc.collect()
            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()
    metrics["total_time"] = time.time() - overall_start

    final_context = max(metrics["stage_losses"]) if metrics["stage_losses"] else 0
    os.makedirs(args.output_dir, exist_ok=True)
    model.save_pretrained(args.output_dir)
    tokenizer.save_pretrained(args.output_dir)
    with open(os.path.join(args.output_dir, "training_metrics.json"), "w") as f:
        json.dump({k: ({str(kk): vv for kk, vv in v.items()} if isinstance(v, dict) else v)
                   for k, v in metrics.items()}, f, indent=2)
    print(f"Adapter saved to {args.output_dir} (last completed stage: {final_context // 1000}K)")
    return model, tokenizer, metrics


def evaluate(args, dataset):
    """Eval loss per stage on the held-out split (the only metric the notebook
    computes). Loads the adapter from --adapter or --output-dir."""
    adapter = args.adapter or args.output_dir
    model, tokenizer = load_model(adapter)
    results = {}
    for stage_idx, stage_length in enumerate(CONFIG["progressive_stages"]):
        stage_eval = Dataset.from_list([ex for ex in dataset["test"] if ex["stage_length"] <= stage_length])
        if len(stage_eval) == 0:
            continue
        trainer = make_trainer(model, tokenizer,
                               make_training_args(os.path.join(args.work_dir, "eval_tmp")),
                               stage_eval, stage_eval, stage_length)
        ev = trainer.evaluate()
        results[str(stage_length)] = ev.get("eval_loss")
        print(f"Stage {stage_idx + 1} ({stage_length // 1000}K): eval loss {ev.get('eval_loss', 0):.4f}")
        del trainer
        gc.collect()
        torch.cuda.empty_cache()
    os.makedirs(args.output_dir, exist_ok=True)
    with open(os.path.join(args.output_dir, "evaluation_results.json"), "w") as f:
        json.dump(results, f, indent=2)
    return results


def push_adapter(args, metrics, dataset_name):
    from huggingface_hub import HfApi
    repo_id = args.push_to_hub
    final_context = max(metrics["stage_losses"]) if metrics.get("stage_losses") else CONFIG["progressive_stages"][-1]
    stages = "\n".join(f"- Stage {i + 1}: {s // 1000}K tokens (train loss {metrics['stage_losses'][s]:.4f})"
                       for i, s in enumerate(CONFIG["progressive_stages"]) if s in metrics.get("stage_losses", {}))
    card = f"""---
base_model: {CONFIG['model_name']}
tags:
- ellora
- lora
- long-context
- progressive-training
- unsloth
- vllm
- peft
library_name: peft
license: apache-2.0
datasets:
- {dataset_name}
---

# {repo_id}

Progressive long-context LoRA for {CONFIG['model_name']}, trained with Ellora
recipe 4 (https://github.com/codelion/ellora). Training max_seq_length per stage:
{' -> '.join(f'{s // 1000}K' for s in CONFIG['progressive_stages'])}.

{stages}

LoRA rank {CONFIG['lora_r']}, alpha {CONFIG['lora_alpha']}, rsLoRA, learning rate {CONFIG['learning_rate']}.
Only training and eval loss were measured; no long-context retrieval benchmark was run.
"""
    with open(os.path.join(args.output_dir, "README.md"), "w") as f:
        f.write(card)
    api = HfApi()
    api.create_repo(repo_id=repo_id, exist_ok=True)
    api.upload_folder(folder_path=args.output_dir, repo_id=repo_id, repo_type="model")
    print(f"Pushed: https://huggingface.co/{repo_id}")


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="Ellora recipe 4: progressive long-context repository LoRA (vLLM + Unsloth).")
    p.add_argument("--model", default=CONFIG["model_name"], help="Base model id (default: %(default)s)")
    p.add_argument("--output-dir", default="./models/progressive_adapter",
                   help="Where the adapter and metrics go (default: %(default)s)")
    p.add_argument("--work-dir", default=".",
                   help="Where repositories/, dataset/ and checkpoints go (default: %(default)s)")
    p.add_argument("--stages", default=",".join(str(s) for s in CONFIG["progressive_stages"]),
                   help="Comma-separated stage lengths in tokens (default: %(default)s)")
    p.add_argument("--max-context", type=int, default=None,
                   help="max_seq_length used to load the model (default: largest stage). "
                        "Unsloth scales RoPE above the native 32,768")
    p.add_argument("--repo-path", action="append", default=None,
                   help="Local repository to use instead of cloning (repeatable)")
    p.add_argument("--repos-per-stage", type=int, default=CONFIG["repos_per_stage"])
    p.add_argument("--num-samples", "--tasks-per-repo", dest="tasks_per_repo", type=int,
                   default=CONFIG["tasks_per_repo"], help="Questions generated per repo per stage (default: %(default)s)")
    p.add_argument("--epochs", type=int, default=CONFIG["num_epochs_per_stage"], help="Epochs per stage")
    p.add_argument("--max-steps", type=int, default=-1,
                   help="Cap on optimizer steps per stage, -1 for none (not in the notebook)")
    p.add_argument("--batch-size", type=int, default=CONFIG["batch_size"])
    p.add_argument("--grad-accum", type=int, default=CONFIG["gradient_accumulation_steps"])
    p.add_argument("--lr", type=float, default=CONFIG["learning_rate"])
    p.add_argument("--lora-r", type=int, default=CONFIG["lora_r"])
    p.add_argument("--lora-alpha", type=int, default=CONFIG["lora_alpha"])
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--use-hub-dataset", nargs="?", const="codelion/Qwen2.5-Coder-0.5B-Instruct-progressive-2M-context",
                   default=None, metavar="NAME",
                   help="Load a published dataset instead of generating (default name: %(const)s)")
    p.add_argument("--generate-only", action="store_true", help="Only build and save the dataset")
    p.add_argument("--skip-eval", action="store_true", help="Skip per-stage eval loss")
    p.add_argument("--eval-only", action="store_true",
                   help="Compute per-stage eval loss for --adapter (needs --use-hub-dataset or a saved dataset)")
    p.add_argument("--adapter", default=None, help="Adapter path or Hub id for --eval-only")
    p.add_argument("--push-to-hub", default=None, metavar="REPO", help="Push the adapter (off by default)")
    p.add_argument("--push-dataset", default=None, metavar="REPO", help="Push generated data (off by default)")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    stages = sorted(int(s) for s in args.stages.split(",") if s.strip())
    if not 1 <= len(stages) <= 4:
        sys.exit("--stages takes 1 to 4 lengths (the task templates and generation limits are defined for 4 stages)")
    CONFIG.update({
        "model_name": args.model,
        "progressive_stages": stages,
        "max_seq_length": args.max_context or max(stages),
        "repos_per_stage": args.repos_per_stage,
        "tasks_per_repo": args.tasks_per_repo,
        "num_epochs_per_stage": args.epochs,
        "max_steps": args.max_steps,
        "batch_size": args.batch_size,
        "gradient_accumulation_steps": args.grad_accum,
        "learning_rate": args.lr,
        "lora_r": args.lora_r,
        "lora_alpha": args.lora_alpha,
    })
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    os.makedirs(args.work_dir, exist_ok=True)

    if not args.generate_only:
        _import_unsloth()  # before transformers, as in the notebook

    if args.eval_only:
        _import_data_deps()
        saved = os.path.join(args.work_dir, "dataset")
        if args.use_hub_dataset:
            from datasets import load_dataset
            dataset = load_dataset(args.use_hub_dataset)
        elif os.path.isdir(saved):
            from datasets import load_from_disk
            dataset = load_from_disk(saved)
        else:
            sys.exit("--eval-only needs --use-hub-dataset or a dataset saved in --work-dir/dataset")
        evaluate(args, dataset)
        return

    dataset, dataset_name = generate_data(args)
    if args.generate_only:
        return
    _seed_everything(args.seed)
    _, _, metrics = train(args, dataset)
    if args.push_to_hub:
        push_adapter(args, metrics, args.push_dataset or dataset_name)


if __name__ == "__main__":
    main()
