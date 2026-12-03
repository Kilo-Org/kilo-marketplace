#!/usr/bin/env python3
"""Ellora recipe 3: tool calling LoRA trained on real tool execution traces.

Extracted from Ellora_Recipe_3_Enhanced_Tool_Calling_and_Code_Understanding.ipynb
in codelion/ellora (Apache-2.0):
https://github.com/codelion/ellora/blob/main/Ellora_Recipe_3_Enhanced_Tool_Calling_and_Code_Understanding.ipynb

What it does (same logic as the notebook):
  1. Writes two small sample codebases (a Flask app and a Node.js API), or uses
     --repo-path, and runs a read-only tool executor (list_directory,
     search_files, read_file, read_multiple_files, get_file_info) on it.
  2. Picks coding scenarios from fixed prompt lists, maps each to a tool
     template, executes the tools for real, filters by quality thresholds, and
     stores OpenAI-style messages + tool schemas.
  3. Trains a LoRA adapter (r=64, alpha=128, all attention and MLP projections)
     on a 4-bit NF4 base with a plain PyTorch loop (AdamW, lr 1e-5, grad accum 8).
  4. Evaluates on 5 fixed scenarios: generate text, parse tool calls with
     keyword/regex heuristics, execute them, count a scenario as successful if
     at least 70% of its parsed tool calls returned no error.

Requirements (CUDA GPU; bitsandbytes 4-bit loading does not run on Apple silicon):
  pip install "transformers>=4.36.0" "peft>=0.7.0" "bitsandbytes>=0.41.0" \
      "accelerate>=0.24.0" "datasets>=3.14.0" "torch>=2.0.0" numpy tqdm huggingface_hub

Data generation alone (--generate-only) needs only numpy and tqdm.
The base model meta-llama/Llama-3.2-1B-Instruct is gated on Hugging Face: accept
the license and log in (huggingface-cli login) before training.

Changes from the notebook: matplotlib plots, interactive login() and Colab
installs are removed; paths, sample counts and steps are command-line options;
--max-steps (optional) caps the number of micro-batches; the adapter push is
opt-in through --push-to-hub; the notebook's unused FP16 copy of the base model
(passed to the data generator but never called) is not loaded.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
import tempfile
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

# Experiment configuration (cell "Configuration" in the notebook). main()
# overrides a few keys from the command line.
CONFIG = {
    # Model settings
    "model_name": "meta-llama/Llama-3.2-1B-Instruct",
    "cache_dir": "./models",

    # Data generation (Magpie + Tool Execution)
    "num_train_samples": 1000,
    "num_eval_samples": 200,
    "max_query_length": 2048,
    "max_response_length": 4096,
    "generation_temperature": 0.6,
    "tool_sequence_max_length": 8,  # Max tools per sequence

    # LoRA configuration
    "lora_r": 64,
    "lora_alpha": 128,
    "lora_dropout": 0.1,
    "target_modules": ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],

    # Training settings
    "batch_size": 1,
    "gradient_accumulation_steps": 8,
    "max_grad_norm": 1.0,
    "learning_rate": 1e-5,
    "num_epochs": 2,
    "warmup_ratio": 0.1,  # defined in the notebook but never used by its training loop
    "weight_decay": 0.01,
    "max_steps": None,  # script addition: optional cap on micro-batches

    # Tool execution settings
    "safety_mode": True,  # Only allow safe operations
    "max_file_size": 100000,  # Max file size to read (100KB)
    "max_files_per_operation": 10,  # Max files per tool call

    # Evaluation settings
    "eval_steps": 100,
    "save_steps": 200,
    "logging_steps": 25,

    # Quality thresholds
    "min_tools_per_sequence": 3,
    "max_tools_per_sequence": 10,
    "min_success_rate": 0.8,
}

# Heavy dependencies are bound lazily so that `--help` works without them.
np = None
tqdm = None
torch = None
Dataset = None


def _import_data_deps():
    global np, tqdm
    import numpy as _np
    from tqdm.auto import tqdm as _tqdm
    np = _np
    tqdm = _tqdm


def _import_train_deps():
    global torch, Dataset
    _import_data_deps()
    import torch as _torch
    from datasets import Dataset as _Dataset
    torch = _torch
    Dataset = _Dataset


def _seed_everything(seed: int = 42):
    random.seed(seed)
    if np is not None:
        np.random.seed(seed)
    if torch is not None:
        torch.manual_seed(seed)


# ---------------------------------------------------------------------------
# Tool execution engine and OpenAI-format tool definitions (notebook cell 11)
# ---------------------------------------------------------------------------
class SafeToolExecutor:
    """Safe tool execution engine for code exploration and modification."""
    
    def __init__(self, base_path: str, safety_mode: bool = True):
        self.base_path = os.path.abspath(base_path)
        self.safety_mode = safety_mode
        self.max_file_size = CONFIG["max_file_size"]
        self.max_files = CONFIG["max_files_per_operation"]
        
        # Ensure base path exists
        os.makedirs(self.base_path, exist_ok=True)
        
    def _validate_path(self, path: str) -> str:
        """Validate and normalize a file path."""
        if not path:
            raise ValueError("Path cannot be empty")
            
        # Resolve relative to base path
        if not os.path.isabs(path):
            path = os.path.join(self.base_path, path)
        
        # Normalize and ensure it's within base path
        path = os.path.abspath(path)
        if not path.startswith(self.base_path):
            raise ValueError(f"Path outside base directory: {path}")
            
        return path
    
    def _is_safe_file(self, path: str) -> bool:
        """Check if file is safe to read/modify."""
        if not os.path.exists(path):
            return True  # New files are okay
            
        # Check file size
        if os.path.getsize(path) > self.max_file_size:
            return False
            
        # Check file extension (allow common code files)
        safe_extensions = {
            '.py', '.js', '.ts', '.jsx', '.tsx', '.java', '.cpp', '.c', '.h',
            '.cs', '.php', '.rb', '.go', '.rs', '.swift', '.kt', '.scala',
            '.txt', '.md', '.json', '.yaml', '.yml', '.xml', '.html', '.css',
            '.sql', '.sh', '.bat', '.ps1', '.dockerfile', '.gitignore'
        }
        
        _, ext = os.path.splitext(path.lower())
        return ext in safe_extensions or not ext  # Allow files without extension
    
    def list_directory(self, path: str = ".") -> Dict[str, Any]:
        """List contents of a directory."""
        try:
            full_path = self._validate_path(path)
            
            if not os.path.exists(full_path):
                return {"error": f"Directory does not exist: {path}"}
                
            if not os.path.isdir(full_path):
                return {"error": f"Path is not a directory: {path}"}
            
            items = []
            try:
                for item in sorted(os.listdir(full_path)):
                    item_path = os.path.join(full_path, item)
                    is_dir = os.path.isdir(item_path)
                    size = 0 if is_dir else os.path.getsize(item_path)
                    
                    items.append({
                        "name": item,
                        "type": "directory" if is_dir else "file",
                        "size": size,
                        "path": os.path.relpath(item_path, self.base_path)
                    })
                    
                    # Limit number of items to prevent overwhelming output
                    if len(items) >= 100:
                        break
                        
            except PermissionError:
                return {"error": f"Permission denied: {path}"}
            
            return {
                "path": path,
                "items": items,
                "total_items": len(items)
            }
            
        except Exception as e:
            return {"error": str(e)}
    
    def search_files(self, query: str, path: str = ".", file_types: List[str] = None, regex: bool = False) -> Dict[str, Any]:
        """Search for files containing specific content or matching patterns."""
        try:
            full_path = self._validate_path(path)
            
            if not os.path.exists(full_path):
                return {"error": f"Directory does not exist: {path}"}
            
            results = []
            file_types = file_types or ['.py', '.js', '.java', '.cpp', '.c', '.h', '.txt', '.md']
            
            # Compile regex if needed
            if regex:
                try:
                    pattern = re.compile(query, re.IGNORECASE)
                except re.error as e:
                    return {"error": f"Invalid regex pattern: {e}"}
            
            files_searched = 0
            for root, dirs, files in os.walk(full_path):
                # Skip hidden directories
                dirs[:] = [d for d in dirs if not d.startswith('.')]
                
                for file in files:
                    if file.startswith('.'):
                        continue
                        
                    file_path = os.path.join(root, file)
                    rel_path = os.path.relpath(file_path, self.base_path)
                    
                    # Check file type
                    _, ext = os.path.splitext(file.lower())
                    if file_types and ext not in file_types:
                        continue
                    
                    # Check if file is safe to read
                    if not self._is_safe_file(file_path):
                        continue
                    
                    try:
                        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                            content = f.read()
                            
                        # Search for query
                        matches = []
                        if regex:
                            for i, line in enumerate(content.split('\n')):
                                if pattern.search(line):
                                    matches.append({
                                        "line_number": i + 1,
                                        "line_content": line.strip()
                                    })
                        else:
                            query_lower = query.lower()
                            for i, line in enumerate(content.split('\n')):
                                if query_lower in line.lower():
                                    matches.append({
                                        "line_number": i + 1,
                                        "line_content": line.strip()
                                    })
                        
                        if matches:
                            results.append({
                                "file": rel_path,
                                "matches": matches[:10],  # Limit matches per file
                                "total_matches": len(matches)
                            })
                            
                    except (UnicodeDecodeError, PermissionError):
                        continue
                    
                    files_searched += 1
                    if files_searched >= 1000:  # Limit total files searched
                        break
                        
                if files_searched >= 1000:
                    break
            
            return {
                "query": query,
                "results": results[:50],  # Limit results
                "total_results": len(results),
                "files_searched": files_searched
            }
            
        except Exception as e:
            return {"error": str(e)}
    
    def read_file(self, path: str) -> Dict[str, Any]:
        """Read contents of a single file."""
        try:
            full_path = self._validate_path(path)
            
            if not os.path.exists(full_path):
                return {"error": f"File does not exist: {path}"}
                
            if not os.path.isfile(full_path):
                return {"error": f"Path is not a file: {path}"}
            
            if not self._is_safe_file(full_path):
                return {"error": f"File not safe to read: {path}"}
            
            try:
                with open(full_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    
                return {
                    "path": path,
                    "content": content,
                    "size": len(content),
                    "lines": len(content.split('\n'))
                }
                
            except UnicodeDecodeError:
                return {"error": f"File contains non-text content: {path}"}
            except PermissionError:
                return {"error": f"Permission denied: {path}"}
                
        except Exception as e:
            return {"error": str(e)}
    
    def read_multiple_files(self, paths: List[str]) -> Dict[str, Any]:
        """Read contents of multiple files."""
        if len(paths) > self.max_files:
            return {"error": f"Too many files requested. Maximum: {self.max_files}"}
        
        results = []
        for path in paths:
            result = self.read_file(path)
            results.append({
                "path": path,
                "result": result
            })
        
        return {
            "files": results,
            "total_files": len(results)
        }
    
    def get_file_info(self, path: str) -> Dict[str, Any]:
        """Get metadata about a file or directory."""
        try:
            full_path = self._validate_path(path)
            
            if not os.path.exists(full_path):
                return {"error": f"Path does not exist: {path}"}
            
            stat_info = os.stat(full_path)
            is_dir = os.path.isdir(full_path)
            
            info = {
                "path": path,
                "type": "directory" if is_dir else "file",
                "size": stat_info.st_size,
                "modified": stat_info.st_mtime,
                "created": stat_info.st_ctime,
            }
            
            if not is_dir:
                _, ext = os.path.splitext(path)
                info["extension"] = ext
                
                # Count lines for text files
                if self._is_safe_file(full_path):
                    try:
                        with open(full_path, 'r', encoding='utf-8') as f:
                            lines = sum(1 for _ in f)
                        info["lines"] = lines
                    except (UnicodeDecodeError, PermissionError):
                        pass
            
            return info
            
        except Exception as e:
            return {"error": str(e)}
    
    def create_file(self, path: str, content: str) -> Dict[str, Any]:
        """Create a new file with given content."""
        if self.safety_mode:
            return {"error": "File creation disabled in safety mode"}
            
        try:
            full_path = self._validate_path(path)
            
            # Check if file already exists
            if os.path.exists(full_path):
                return {"error": f"File already exists: {path}"}
            
            # Create directory if needed
            os.makedirs(os.path.dirname(full_path), exist_ok=True)
            
            # Write content
            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            return {
                "path": path,
                "created": True,
                "size": len(content),
                "lines": len(content.split('\n'))
            }
            
        except Exception as e:
            return {"error": str(e)}
    
    def edit_file(self, path: str, changes: str) -> Dict[str, Any]:
        """Edit an existing file (simplified version)."""
        if self.safety_mode:
            return {"error": "File editing disabled in safety mode"}
            
        try:
            full_path = self._validate_path(path)
            
            if not os.path.exists(full_path):
                return {"error": f"File does not exist: {path}"}
            
            if not self._is_safe_file(full_path):
                return {"error": f"File not safe to edit: {path}"}
            
            # Read original content
            with open(full_path, 'r', encoding='utf-8') as f:
                original_content = f.read()
            
            # For safety, we'll just append the changes as comments
            new_content = original_content + "\n\n# Auto-generated changes:\n" + changes
            
            # Write back
            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(new_content)
            
            return {
                "path": path,
                "edited": True,
                "original_size": len(original_content),
                "new_size": len(new_content),
                "changes_applied": True
            }
            
        except Exception as e:
            return {"error": str(e)}


# Tool function definitions for OpenAI format
TOOL_DEFINITIONS = {
    "list_directory": {
        "type": "function",
        "function": {
            "name": "list_directory",
            "description": "List contents of a directory to explore project structure",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Directory path to list (relative to project root)",
                        "default": "."
                    }
                },
                "required": []
            }
        }
    },
    "search_files": {
        "type": "function",
        "function": {
            "name": "search_files",
            "description": "Search for files containing specific content or patterns",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query or pattern to find"
                    },
                    "path": {
                        "type": "string",
                        "description": "Directory to search in",
                        "default": "."
                    },
                    "file_types": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "File extensions to search (e.g., ['.py', '.js'])"
                    },
                    "regex": {
                        "type": "boolean",
                        "description": "Whether to treat query as regex pattern",
                        "default": False
                    }
                },
                "required": ["query"]
            }
        }
    },
    "read_file": {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read the complete contents of a single file",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "File path to read"
                    }
                },
                "required": ["path"]
            }
        }
    },
    "read_multiple_files": {
        "type": "function",
        "function": {
            "name": "read_multiple_files",
            "description": "Read contents of multiple files at once",
            "parameters": {
                "type": "object",
                "properties": {
                    "paths": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of file paths to read"
                    }
                },
                "required": ["paths"]
            }
        }
    },
    "get_file_info": {
        "type": "function",
        "function": {
            "name": "get_file_info",
            "description": "Get metadata and information about a file or directory",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "File or directory path to inspect"
                    }
                },
                "required": ["path"]
            }
        }
    },
    "create_file": {
        "type": "function",
        "function": {
            "name": "create_file",
            "description": "Create a new file with specified content",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "File path to create"
                    },
                    "content": {
                        "type": "string",
                        "description": "Content to write to the file"
                    }
                },
                "required": ["path", "content"]
            }
        }
    },
    "edit_file": {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "Edit an existing file with specified changes",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "File path to edit"
                    },
                    "changes": {
                        "type": "string",
                        "description": "Changes or modifications to apply"
                    }
                },
                "required": ["path", "changes"]
            }
        }
    }
}

# ---------------------------------------------------------------------------
# Sample codebases (notebook cell 13)
# ---------------------------------------------------------------------------
class SampleCodebaseGenerator:
    """Generate diverse sample codebases for tool calling training."""
    
    def __init__(self, base_dir: str):
        self.base_dir = base_dir
        os.makedirs(base_dir, exist_ok=True)
    
    def create_python_web_app(self, name: str) -> str:
        """Create a sample Python Flask web application."""
        app_dir = os.path.join(self.base_dir, name)
        os.makedirs(app_dir, exist_ok=True)
        
        # Main app file
        app_py = '''
from flask import Flask, render_template, request, jsonify
from models import User, db
import logging

app = Flask(__name__)
app.config['DATABASE_URL'] = 'sqlite:///app.db'

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@app.route('/')
def home():
    """Home page route."""
    users = User.query.all()
    return render_template('index.html', users=users)

@app.route('/api/users', methods=['GET', 'POST'])
def users_api():
    """Users API endpoint."""
    if request.method == 'POST':
        data = request.get_json()
        # TODO: Add input validation
        user = User(name=data['name'], email=data['email'])
        db.session.add(user)
        db.session.commit()
        return jsonify({'status': 'success', 'id': user.id})
    
    users = User.query.all()
    return jsonify([{'id': u.id, 'name': u.name, 'email': u.email} for u in users])

@app.route('/user/<int:user_id>')
def user_profile(user_id):
    """User profile page."""
    user = User.query.get_or_404(user_id)
    return render_template('profile.html', user=user)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
'''
        
        # Models file
        models_py = '''
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class User(db.Model):
    """User model for the application."""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<User {self.name}>'
    
    def to_dict(self):
        """Convert user to dictionary."""
        return {
            'id': self.id,
            'name': self.name,
            'email': self.email,
            'created_at': self.created_at.isoformat()
        }

class Post(db.Model):
    """Post model for user posts."""
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref=db.backref('posts', lazy=True))
'''
        
        # Utils file
        utils_py = '''
import re
import hashlib
from typing import Optional

def validate_email(email: str) -> bool:
    """Validate email format."""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}'
    return re.match(pattern, email) is not None

def hash_password(password: str) -> str:
    """Hash a password for storing."""
    return hashlib.sha256(password.encode()).hexdigest()

def format_username(name: str) -> str:
    """Format username for display."""
    return name.strip().title()

def calculate_user_score(user_id: int) -> float:
    """Calculate user engagement score."""
    # Bug: This function doesn't handle missing users
    # Should add error handling
    from models import User, Post
    user = User.query.get(user_id)
    posts = Post.query.filter_by(user_id=user_id).count()
    return posts * 2.5
'''
        
        # Test file
        test_py = '''
import unittest
from app import app, db
from models import User

class TestUserAPI(unittest.TestCase):
    """Test cases for User API."""
    
    def setUp(self):
        """Set up test fixtures."""
        app.config['TESTING'] = True
        app.config['DATABASE_URL'] = 'sqlite:///:memory:'
        self.client = app.test_client()
        
        with app.app_context():
            db.create_all()
    
    def test_create_user(self):
        """Test user creation."""
        response = self.client.post('/api/users', 
                                  json={'name': 'Test User', 'email': 'test@example.com'})
        self.assertEqual(response.status_code, 200)
        
    def test_get_users(self):
        """Test getting all users."""
        response = self.client.get('/api/users')
        self.assertEqual(response.status_code, 200)

if __name__ == '__main__':
    unittest.main()
'''
        
        # Requirements file
        requirements_txt = '''
Flask==2.3.3
Flask-SQLAlchemy==3.0.5
pytest==7.4.2
requests==2.31.0
python-dotenv==1.0.0
'''
        
        # README
        readme_md = '''
# Flask Web Application

A simple Flask web application with user management.

## Features

- User registration and management
- REST API endpoints
- SQLite database integration
- Basic web interface

## Installation

```bash
pip install -r requirements.txt
python app.py
```

## API Endpoints

- `GET /api/users` - List all users
- `POST /api/users` - Create new user
- `GET /user/<id>` - View user profile

## Testing

```bash
python -m pytest test_app.py
```
'''
        
        # Write all files
        files = {
            'app.py': app_py,
            'models.py': models_py,
            'utils.py': utils_py,
            'test_app.py': test_py,
            'requirements.txt': requirements_txt,
            'README.md': readme_md
        }
        
        for filename, content in files.items():
            with open(os.path.join(app_dir, filename), 'w') as f:
                f.write(content.strip())
        
        return app_dir
    
    def create_javascript_project(self, name: str) -> str:
        """Create a sample JavaScript/Node.js project."""
        project_dir = os.path.join(self.base_dir, name)
        os.makedirs(project_dir, exist_ok=True)
        
        # Package.json
        package_json = '''
{
  "name": "sample-js-project",
  "version": "1.0.0",
  "description": "A sample JavaScript project",
  "main": "index.js",
  "scripts": {
    "start": "node index.js",
    "test": "jest",
    "dev": "nodemon index.js"
  },
  "dependencies": {
    "express": "^4.18.2",
    "axios": "^1.5.0",
    "lodash": "^4.17.21"
  },
  "devDependencies": {
    "jest": "^29.7.0",
    "nodemon": "^3.0.1"
  }
}
'''
        
        # Main server file
        index_js = '''
const express = require('express');
const { calculateStats, formatResponse } = require('./utils');
const dataProcessor = require('./dataProcessor');

const app = express();
const PORT = process.env.PORT || 3000;

app.use(express.json());

// Middleware for logging
app.use((req, res, next) => {
    console.log(`${new Date().toISOString()} - ${req.method} ${req.path}`);
    next();
});

// Routes
app.get('/', (req, res) => {
    res.json({ message: 'Welcome to the API', version: '1.0.0' });
});

app.get('/api/stats', async (req, res) => {
    try {
        const stats = await calculateStats();
        res.json(formatResponse(stats));
    } catch (error) {
        // TODO: Improve error handling
        res.status(500).json({ error: 'Internal server error' });
    }
});

app.post('/api/process', async (req, res) => {
    const { data } = req.body;
    
    if (!data) {
        return res.status(400).json({ error: 'Data is required' });
    }
    
    try {
        const result = await dataProcessor.process(data);
        res.json({ result });
    } catch (error) {
        console.error('Processing error:', error);
        res.status(500).json({ error: 'Processing failed' });
    }
});

app.listen(PORT, () => {
    console.log(`Server running on port ${PORT}`);
});

module.exports = app;
'''
        
        # Utils file
        utils_js = '''
const _ = require('lodash');

/**
 * Calculate statistics from data
 * @returns {Promise<Object>} Statistics object
 */
async function calculateStats() {
    // Simulated async calculation
    await new Promise(resolve => setTimeout(resolve, 100));
    
    return {
        totalUsers: 1250,
        activeUsers: 850,
        avgSessionTime: 12.5,
        timestamp: new Date().toISOString()
    };
}

/**
 * Format API response
 * @param {Object} data - Data to format
 * @returns {Object} Formatted response
 */
function formatResponse(data) {
    return {
        success: true,
        data: data,
        meta: {
            timestamp: new Date().toISOString(),
            version: '1.0.0'
        }
    };
}

/**
 * Validate user input
 * @param {Object} input - Input to validate
 * @returns {boolean} True if valid
 */
function validateInput(input) {
    if (!input || typeof input !== 'object') {
        return false;
    }
    
    // Add more validation logic here
    return true;
}

module.exports = {
    calculateStats,
    formatResponse,
    validateInput
};
'''
        
        # Data processor
        data_processor_js = '''
const _ = require('lodash');

class DataProcessor {
    constructor() {
        this.cache = new Map();
    }
    
    /**
     * Process incoming data
     * @param {Array} data - Data array to process
     * @returns {Promise<Object>} Processed result
     */
    async process(data) {
        if (!Array.isArray(data)) {
            throw new Error('Data must be an array');
        }
        
        // Check cache first
        const cacheKey = this._generateCacheKey(data);
        if (this.cache.has(cacheKey)) {
            return this.cache.get(cacheKey);
        }
        
        // Process data
        const processed = {
            count: data.length,
            sum: _.sum(data.filter(_.isNumber)),
            average: _.mean(data.filter(_.isNumber)),
            unique: _.uniq(data).length,
            types: this._analyzeTypes(data)
        };
        
        // Cache result
        this.cache.set(cacheKey, processed);
        
        return processed;
    }
    
    _generateCacheKey(data) {
        return Buffer.from(JSON.stringify(data)).toString('base64');
    }
    
    _analyzeTypes(data) {
        const types = {};
        data.forEach(item => {
            const type = typeof item;
            types[type] = (types[type] || 0) + 1;
        });
        return types;
    }
}

module.exports = new DataProcessor();
'''
        
        # Test file
        test_js = '''
const request = require('supertest');
const app = require('./index');
const { validateInput } = require('./utils');

describe('API Tests', () => {
    test('GET / should return welcome message', async () => {
        const response = await request(app).get('/');
        expect(response.status).toBe(200);
        expect(response.body.message).toBe('Welcome to the API');
    });
    
    test('GET /api/stats should return statistics', async () => {
        const response = await request(app).get('/api/stats');
        expect(response.status).toBe(200);
        expect(response.body.success).toBe(true);
        expect(response.body.data).toHaveProperty('totalUsers');
    });
    
    test('POST /api/process should process data', async () => {
        const testData = [1, 2, 3, 4, 5];
        const response = await request(app)
            .post('/api/process')
            .send({ data: testData });
        
        expect(response.status).toBe(200);
        expect(response.body.result.count).toBe(5);
        expect(response.body.result.sum).toBe(15);
    });
});

describe('Utils Tests', () => {
    test('validateInput should work correctly', () => {
        expect(validateInput({ key: 'value' })).toBe(true);
        expect(validateInput(null)).toBe(false);
        expect(validateInput('string')).toBe(false);
    });
});
'''
        
        # Write all files
        files = {
            'package.json': package_json,
            'index.js': index_js,
            'utils.js': utils_js,
            'dataProcessor.js': data_processor_js,
            'index.test.js': test_js
        }
        
        for filename, content in files.items():
            with open(os.path.join(project_dir, filename), 'w') as f:
                f.write(content.strip())
        
        return project_dir
    
    def create_all_sample_projects(self) -> List[str]:
        """Create all sample projects for testing."""
        projects = []
        
        # Create different types of projects
        projects.append(self.create_python_web_app("flask-user-app"))
        projects.append(self.create_javascript_project("node-api-server"))
        
        return projects

# ---------------------------------------------------------------------------
# Tool calling data generation (notebook cell 15)
# ---------------------------------------------------------------------------
class ToolCallingDataGenerator:
    """Generates tool calling data using Magpie approach with real execution."""

    def __init__(self, model, tokenizer, tool_executor, config: dict):
        self.model = model
        self.tokenizer = tokenizer
        self.tool_executor = tool_executor
        self.config = config

        # Coding scenario categories for Magpie generation
        self.scenario_categories = [
            "code_exploration",    # Understanding unfamiliar code
            "bug_hunting",        # Finding and diagnosing issues
            "feature_addition",   # Adding new functionality
            "refactoring",        # Improving code structure
            "optimization",       # Performance improvements
            "documentation",      # Understanding and documenting code
            "testing",           # Writing or analyzing tests
            "security_audit",    # Security analysis
        ]

        # Tool calling templates for different scenarios
        self.tool_templates = self._create_tool_templates()

        # Create dataset name
        model_name = config["model_name"].split("/")[-1]
        self.dataset_name = f"codelion/{model_name}-magpie-tool-calling"

    def _create_tool_templates(self) -> Dict[str, Dict]:
        """Create tool calling templates for different coding scenarios."""
        return {
            "code_exploration": {
                "triggers": ["understand", "explore", "how does", "what is", "explain", "analyze"],
                "sequence": [
                    ("list_directory", {"path": "."}),
                    ("search_files", {"query": "{key_terms}", "file_types": [".py", ".js", ".java"]}),
                    ("read_file", {"path": "{main_file}"}),
                    ("search_files", {"query": "{related_terms}"}),
                    ("read_multiple_files", {"paths": "{related_files}"})
                ],
                "max_tools": 5
            },
            "bug_hunting": {
                "triggers": ["bug", "error", "issue", "problem", "not working", "broken", "fails"],
                "sequence": [
                    ("search_files", {"query": "{error_keywords}"}),
                    ("read_file", {"path": "{suspect_file}"}),
                    ("search_files", {"query": "test", "file_types": [".py", ".js"]}),
                    ("read_multiple_files", {"paths": "{test_files}"}),
                    ("search_files", {"query": "{error_handling}"})
                ],
                "max_tools": 6
            },
            "feature_addition": {
                "triggers": ["add", "implement", "create", "build", "new feature", "extend"],
                "sequence": [
                    ("search_files", {"query": "{similar_feature}"}),
                    ("read_file", {"path": "{template_file}"}),
                    ("list_directory", {"path": "{target_module}"}),
                    ("get_file_info", {"path": "{target_file}"}),
                    ("read_multiple_files", {"paths": "{related_files}"})
                ],
                "max_tools": 5
            },
            "refactoring": {
                "triggers": ["refactor", "improve", "optimize", "clean up", "restructure"],
                "sequence": [
                    ("search_files", {"query": "{target_functionality}"}),
                    ("read_multiple_files", {"paths": "{all_related_files}"}),
                    ("search_files", {"query": "def", "regex": True}),
                    ("get_file_info", {"path": "{target_file}"})
                ],
                "max_tools": 4
            }
        }

    def dataset_exists_on_hf(self) -> bool:
        """Check if the dataset already exists on Hugging Face Hub."""
        try:
            from huggingface_hub import dataset_info
            dataset_info(self.dataset_name)
            return True
        except Exception:
            return False

    def load_existing_dataset(self) -> Tuple[Optional[List[Dict]], Optional[List[Dict]]]:
        """Load existing dataset from Hugging Face Hub."""
        print(f"Loading existing dataset from HF Hub: {self.dataset_name}")

        try:
            from datasets import load_dataset
            dataset = load_dataset(self.dataset_name)

            train_data = [dict(item) for item in dataset["train"]]
            eval_data = [dict(item) for item in dataset["validation"]]

            print(f"Successfully loaded dataset:")
            print(f"  Training samples: {len(train_data)}")
            print(f"  Evaluation samples: {len(eval_data)}")

            return train_data, eval_data

        except Exception as e:
            print(f"Error loading dataset: {e}")
            print("Will generate new dataset instead...")
            return None, None

    def push_dataset_to_hf(self, train_data: List[Dict], eval_data: List[Dict]):
        """Push the generated dataset to Hugging Face Hub."""
        print(f"Pushing dataset to HF Hub: {self.dataset_name}")

        try:
            from datasets import Dataset, DatasetDict

            train_dataset = Dataset.from_list(train_data)
            eval_dataset = Dataset.from_list(eval_data)

            dataset_dict = DatasetDict({
                "train": train_dataset,
                "validation": eval_dataset
            })

            dataset_dict.push_to_hub(
                self.dataset_name,
                private=False
            )

            print(f"Dataset successfully pushed to: https://huggingface.co/datasets/{self.dataset_name}")

        except Exception as e:
            print(f"Error pushing dataset to HF Hub: {e}")
            print("Dataset generation completed but not uploaded to HF Hub")

    def generate_coding_scenario(self) -> str:
        """Generate a coding scenario using Magpie approach."""
        category = random.choice(self.scenario_categories)

        # Category-specific prompt templates
        prompts_by_category = {
            "code_exploration": [
                "Help me understand how the user authentication system works in this codebase",
                "I need to explore the database models and their relationships",
                "Can you analyze how the API endpoints are structured?",
                "Show me how error handling is implemented across the project",
                "I want to understand the configuration and setup process"
            ],
            "bug_hunting": [
                "There's a bug where users can't log in, help me find the issue",
                "The API is returning 500 errors, help me debug this",
                "Memory leak in the data processing module, help me track it down",
                "Tests are failing but I'm not sure why",
                "Users report slow performance, help me identify bottlenecks"
            ],
            "feature_addition": [
                "Add input validation to the user registration form",
                "Implement password reset functionality",
                "Add logging to track user activities",
                "Create an admin dashboard for user management",
                "Add email notifications for important events"
            ],
            "refactoring": [
                "Refactor the large controller function into smaller methods",
                "Clean up the database query logic and make it more efficient",
                "Reorganize the utility functions for better maintainability",
                "Split the monolithic service class into focused components",
                "Improve error handling consistency across the application"
            ]
        }

        # Select a prompt from the category
        if category in prompts_by_category:
            return random.choice(prompts_by_category[category])
        else:
            return f"Help me analyze and work with this {category} task in the codebase"

    def extract_scenario_context(self, scenario: str) -> Dict[str, Any]:
        """Extract context from the scenario for tool parameter filling."""
        # Extract key terms and classify the scenario
        scenario_lower = scenario.lower()
        
        # Determine scenario type
        scenario_type = "general"
        for category, template in self.tool_templates.items():
            if any(trigger in scenario_lower for trigger in template["triggers"]):
                scenario_type = category
                break
        
        # Extract key terms
        technical_terms = []
        common_terms = [
            "user", "auth", "login", "api", "database", "model", "test", "error",
            "function", "class", "method", "endpoint", "route", "config", "utils"
        ]
        
        for term in common_terms:
            if term in scenario_lower:
                technical_terms.append(term)
        
        # Extract file type preferences
        file_types = [".py", ".js"]  # Default
        if "python" in scenario_lower or ".py" in scenario_lower:
            file_types = [".py"]
        elif "javascript" in scenario_lower or "node" in scenario_lower or ".js" in scenario_lower:
            file_types = [".js"]
        
        return {
            "scenario_type": scenario_type,
            "key_terms": technical_terms,
            "file_types": file_types,
            "primary_term": technical_terms[0] if technical_terms else "main"
        }

    def execute_tool_sequence(self, scenario: str, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Execute a sequence of tools based on the scenario."""
        scenario_type = context["scenario_type"]
        
        if scenario_type not in self.tool_templates:
            scenario_type = "code_exploration"  # Default
        
        template = self.tool_templates[scenario_type]
        sequence = template["sequence"]
        
        results = []
        available_files = []
        
        for i, (tool_name, base_params) in enumerate(sequence):
            try:
                # Fill template parameters with context
                filled_params = self._fill_template_params(base_params, context, available_files)
                
                # Execute the tool
                tool_result = self._execute_single_tool(tool_name, filled_params)
                
                # Store result
                results.append({
                    "tool_call_id": f"call_{i}",
                    "tool_name": tool_name,
                    "parameters": filled_params,
                    "result": tool_result,
                    "success": "error" not in tool_result
                })
                
                # Update available files for next tools
                self._update_available_files(tool_result, available_files)
                
                # Stop if we hit too many errors
                error_count = sum(1 for r in results if not r["success"])
                if error_count >= 3:
                    break
                    
            except Exception as e:
                results.append({
                    "tool_call_id": f"call_{i}",
                    "tool_name": tool_name,
                    "parameters": filled_params if 'filled_params' in locals() else base_params,
                    "result": {"error": str(e)},
                    "success": False
                })
                
        return results

    def _fill_template_params(self, params: Dict, context: Dict, available_files: List[str]) -> Dict:
        """Fill template parameters with actual values."""
        filled = {}
        
        for key, value in params.items():
            if isinstance(value, str) and value.startswith("{") and value.endswith("}"):
                # Template parameter
                param_name = value[1:-1]
                
                if param_name == "key_terms" and context["key_terms"]:
                    filled[key] = context["key_terms"][0]
                elif param_name == "related_terms" and len(context["key_terms"]) > 1:
                    filled[key] = context["key_terms"][1]
                elif param_name == "main_file" and available_files:
                    # Choose a main file from available ones
                    main_files = [f for f in available_files if any(ext in f for ext in context["file_types"])]
                    filled[key] = main_files[0] if main_files else available_files[0]
                elif param_name == "related_files":
                    # Select up to 3 related files
                    filled[key] = available_files[:3]
                elif param_name in ["suspect_file", "template_file", "target_file"]:
                    # Choose an appropriate file
                    if available_files:
                        filled[key] = available_files[0]
                    else:
                        filled[key] = "main.py" if ".py" in context["file_types"] else "index.js"
                else:
                    # Use primary term or default
                    filled[key] = context.get("primary_term", "main")
            else:
                filled[key] = value
        
        return filled

    def _execute_single_tool(self, tool_name: str, params: Dict) -> Dict:
        """Execute a single tool with given parameters."""
        if hasattr(self.tool_executor, tool_name):
            tool_method = getattr(self.tool_executor, tool_name)
            return tool_method(**params)
        else:
            return {"error": f"Unknown tool: {tool_name}"}

    def _update_available_files(self, tool_result: Dict, available_files: List[str]):
        """Update the list of available files based on tool results."""
        if "error" in tool_result:
            return
        
        # Extract file paths from different tool results
        if "items" in tool_result:  # list_directory result
            for item in tool_result["items"]:
                if item["type"] == "file":
                    available_files.append(item["path"])
        
        elif "results" in tool_result:  # search_files result
            for result in tool_result["results"]:
                if result["file"] not in available_files:
                    available_files.append(result["file"])
        
        elif "path" in tool_result:  # read_file result
            if tool_result["path"] not in available_files:
                available_files.append(tool_result["path"])

    def validate_tool_sequence(self, scenario: str, tool_results: List[Dict]) -> Dict[str, Any]:
        """Validate the quality of a tool calling sequence."""
        if not tool_results:
            return {"valid": False, "reason": "No tool results"}
        
        # Count successful tools
        successful_tools = sum(1 for r in tool_results if r["success"])
        success_rate = successful_tools / len(tool_results)
        
        # Check minimum requirements
        if len(tool_results) < CONFIG["min_tools_per_sequence"]:
            return {"valid": False, "reason": "Too few tools used"}
        
        if len(tool_results) > CONFIG["max_tools_per_sequence"]:
            return {"valid": False, "reason": "Too many tools used"}
        
        if success_rate < CONFIG["min_success_rate"]:
            return {"valid": False, "reason": f"Low success rate: {success_rate:.2f}"}
        
        # Check for tool diversity
        unique_tools = len(set(r["tool_name"] for r in tool_results))
        if unique_tools < 2:
            return {"valid": False, "reason": "Insufficient tool diversity"}
        
        # Check for meaningful results
        has_file_content = any("content" in str(r["result"]) for r in tool_results if r["success"])
        has_search_results = any("results" in str(r["result"]) for r in tool_results if r["success"])
        
        if not (has_file_content or has_search_results):
            return {"valid": False, "reason": "No meaningful results"}
        
        return {
            "valid": True,
            "quality_score": success_rate * unique_tools,
            "success_rate": success_rate,
            "tool_count": len(tool_results),
            "unique_tools": unique_tools
        }

    def format_for_training(self, scenario: str, tool_results: List[Dict]) -> Dict[str, Any]:
        """Format the scenario and results for OpenAI training format."""
        # Create messages in OpenAI format
        messages = [
            {
                "role": "user",
                "content": scenario
            }
        ]
        
        # Add tool calls
        tool_calls = []
        for result in tool_results:
            tool_calls.append({
                "id": result["tool_call_id"],
                "type": "function",
                "function": {
                    "name": result["tool_name"],
                    "arguments": json.dumps(result["parameters"])
                }
            })
        
        if tool_calls:
            messages.append({
                "role": "assistant",
                "content": None,
                "tool_calls": tool_calls
            })
            
            # Add tool results
            for result in tool_results:
                messages.append({
                    "role": "tool",
                    "tool_call_id": result["tool_call_id"],
                    "content": json.dumps(result["result"])
                })
            
            # Add final assistant response
            summary = self._generate_summary_response(scenario, tool_results)
            messages.append({
                "role": "assistant",
                "content": summary
            })
        
        # Get available tools for this scenario
        tools = [TOOL_DEFINITIONS[result["tool_name"]] for result in tool_results]
        unique_tools = []
        seen_names = set()
        for tool in tools:
            tool_name = tool["function"]["name"]
            if tool_name not in seen_names:
                unique_tools.append(tool)
                seen_names.add(tool_name)
        
        return {
            "messages": messages,
            "tools": unique_tools
        }

    def _generate_summary_response(self, scenario: str, tool_results: List[Dict]) -> str:
        """Generate a summary response based on the tool execution results."""
        successful_tools = [r for r in tool_results if r["success"]]
        
        if not successful_tools:
            return "I encountered some issues while analyzing the codebase. Let me try a different approach."
        
        # Generate a contextual summary
        tool_names = [r["tool_name"] for r in successful_tools]
        
        if "search_files" in tool_names and "read_file" in tool_names:
            return "I've searched through the codebase and examined the relevant files. Based on my analysis of the code structure and implementation, I can now provide insights about your request."
        elif "list_directory" in tool_names:
            return "I've explored the project structure and identified the key components. Let me analyze the relevant files to understand the implementation."
        else:
            return "I've analyzed the codebase using the available tools. Here's what I found based on the examination of the files and their contents."

    def generate_dataset(self, num_samples: int, split: str = "train") -> List[Dict]:
        """Generate a dataset of tool calling examples."""
        print(f"Generating {num_samples} {split} tool calling samples...")
        
        dataset = []
        
        for i in tqdm(range(num_samples), desc=f"Generating {split} data"):
            try:
                # Generate scenario
                scenario = self.generate_coding_scenario()
                
                # Extract context
                context = self.extract_scenario_context(scenario)
                
                # Execute tool sequence
                tool_results = self.execute_tool_sequence(scenario, context)
                
                # Validate quality
                validation = self.validate_tool_sequence(scenario, tool_results)
                
                if validation["valid"]:
                    # Format for training
                    training_example = self.format_for_training(scenario, tool_results)
                    
                    # Add metadata
                    training_example.update({
                        "scenario": scenario,
                        "context": context,
                        "validation": validation,
                        "tool_sequence_length": len(tool_results),
                        "success_rate": validation["success_rate"]
                    })
                    
                    dataset.append(training_example)
                
            except Exception as e:
                print(f"Error generating sample {i}: {e}")
                continue
        
        print(f"Generated {len(dataset)} valid tool calling examples")
        
        # Show statistics
        if dataset:
            avg_tools = np.mean([item["tool_sequence_length"] for item in dataset])
            avg_success_rate = np.mean([item["success_rate"] for item in dataset])
            
            print(f"Dataset statistics:")
            print(f"  Average tools per sequence: {avg_tools:.1f}")
            print(f"  Average success rate: {avg_success_rate:.2f}")
            
            # Count tool usage
            tool_usage = defaultdict(int)
            for item in dataset:
                for tool in item["tools"]:
                    tool_usage[tool["function"]["name"]] += 1
            
            print(f"  Tool usage distribution:")
            for tool_name, count in sorted(tool_usage.items()):
                print(f"    {tool_name}: {count}")
        
        return dataset

# ---------------------------------------------------------------------------
# LoRA training loop (notebook cell 17)
# ---------------------------------------------------------------------------
class ToolCallingTrainer:
    """Custom trainer for tool calling LoRA fine-tuning."""

    def __init__(self, model, tokenizer, config):
        self.model = model
        self.tokenizer = tokenizer
        self.config = config

        # Training metrics
        self.metrics = {
            "train_loss": [],
            "eval_loss": [],
            "tool_accuracy": [],
            "sequence_success_rate": [],
            "step": 0
        }

    def prepare_training_data(self, dataset: List[Dict]) -> Dataset:
        """Prepare the dataset for training."""
        print(f"Preparing {len(dataset)} samples for training...")

        training_texts = []
        
        for item in dataset:
            # Convert messages to training text
            conversation = self._format_conversation(item["messages"], item.get("tools", []))
            training_texts.append(conversation)

        # Tokenize all conversations
        tokenized = self.tokenizer(
            training_texts,
            truncation=True,
            padding=False,
            max_length=CONFIG["max_query_length"],
            return_tensors=None
        )

        # Create dataset
        dataset_dict = {
            "input_ids": tokenized["input_ids"],
            "attention_mask": tokenized["attention_mask"]
        }

        return Dataset.from_dict(dataset_dict)

    def _format_conversation(self, messages: List[Dict], tools: List[Dict]) -> str:
        """Format a conversation for training."""
        formatted = ""
        
        # Add tool definitions at the start
        if tools:
            formatted += "Available tools:\n"
            for tool in tools:
                tool_name = tool["function"]["name"]
                tool_desc = tool["function"]["description"]
                formatted += f"- {tool_name}: {tool_desc}\n"
            formatted += "\n"

        # Add conversation
        for message in messages:
            role = message["role"]
            content = message.get("content", "")

            if role == "user":
                formatted += f"User: {content}\n\n"
            elif role == "assistant":
                if message.get("tool_calls"):
                    formatted += "Assistant: I'll help you with that. Let me use some tools to analyze the codebase.\n\n"
                    for tool_call in message["tool_calls"]:
                        tool_name = tool_call["function"]["name"]
                        args = tool_call["function"]["arguments"]
                        formatted += f"Tool call: {tool_name}({args})\n"
                elif content:
                    formatted += f"Assistant: {content}\n\n"
            elif role == "tool":
                # Summarize tool results to avoid overwhelming the model
                result_summary = self._summarize_tool_result(message["content"])
                formatted += f"Tool result: {result_summary}\n"

        return formatted.strip()

    def _summarize_tool_result(self, content: str) -> str:
        """Summarize tool results for training."""
        try:
            result = json.loads(content)
            
            if "error" in result:
                return f"Error: {result['error']}"
            elif "items" in result:  # list_directory
                count = len(result["items"])
                return f"Found {count} items in directory"
            elif "results" in result:  # search_files
                count = len(result["results"])
                return f"Found {count} matching files"
            elif "content" in result:  # read_file
                lines = result.get("lines", 0)
                return f"Read file with {lines} lines"
            else:
                return "Tool executed successfully"
        except:
            return "Tool result received"

    def compute_loss(self, batch):
        """Compute training loss for a batch."""
        inputs = {key: val.to(self.model.device) for key, val in batch.items() if key in ["input_ids", "attention_mask"]}
        
        # For causal LM, labels are the same as input_ids
        inputs["labels"] = inputs["input_ids"].clone()
        
        outputs = self.model(**inputs)
        return outputs.loss

    def train_step(self, batch):
        """Perform a single training step."""
        self.model.train()
        
        loss = self.compute_loss(batch)
        
        # Scale loss for gradient accumulation
        loss = loss / self.config["gradient_accumulation_steps"]
        loss.backward()
        
        return loss.item() * self.config["gradient_accumulation_steps"]

    def evaluate(self, eval_dataset):
        """Evaluate the model on the evaluation dataset."""
        self.model.eval()
        
        total_loss = 0.0
        num_batches = 0
        
        # Simple evaluation on a subset
        eval_size = min(50, len(eval_dataset))
        
        for i in range(0, eval_size, self.config["batch_size"]):
            end_idx = min(i + self.config["batch_size"], eval_size)
            batch_data = eval_dataset[i:end_idx]
            
            # Prepare batch
            batch = self.tokenizer.pad(
                batch_data,
                padding=True,
                return_tensors="pt"
            )
            
            with torch.no_grad():
                loss = self.compute_loss(batch)
                total_loss += loss.item()
                num_batches += 1
        
        avg_loss = total_loss / num_batches if num_batches > 0 else 0.0
        
        self.model.train()
        return avg_loss

    def train(self, train_dataset, eval_dataset):
        """Main training loop."""
        print("Starting tool calling LoRA training...")
        
        # Prepare datasets
        train_dataset = self.prepare_training_data(train_dataset)
        eval_dataset = self.prepare_training_data(eval_dataset)
        
        # Setup optimizer
        optimizer = torch.optim.AdamW(
            self.model.parameters(),
            lr=self.config["learning_rate"],
            weight_decay=self.config["weight_decay"]
        )
        
        # Calculate training steps
        steps_per_epoch = len(train_dataset) // self.config["batch_size"]
        total_steps = steps_per_epoch * self.config["num_epochs"]
        if self.config.get("max_steps"):  # script addition: optional cap
            total_steps = min(total_steps, self.config["max_steps"])
        
        print(f"Training for {total_steps} steps ({steps_per_epoch} steps/epoch)")
        
        progress_bar = tqdm(total=total_steps, desc="Training")
        
        global_step = 0
        
        for epoch in range(self.config["num_epochs"]):
            epoch_losses = []
            
            # Shuffle training data
            train_dataset = train_dataset.shuffle(seed=42 + epoch)
            
            for i in range(0, len(train_dataset), self.config["batch_size"]):
                # Get batch
                end_idx = min(i + self.config["batch_size"], len(train_dataset))
                batch_data = train_dataset[i:end_idx]
                
                # Prepare batch
                batch = self.tokenizer.pad(
                    batch_data,
                    padding=True,
                    return_tensors="pt"
                )
                
                # Training step
                loss = self.train_step(batch)
                epoch_losses.append(loss)
                
                # Gradient accumulation
                if (global_step + 1) % self.config["gradient_accumulation_steps"] == 0:
                    torch.nn.utils.clip_grad_norm_(self.model.parameters(), self.config["max_grad_norm"])
                    optimizer.step()
                    optimizer.zero_grad()
                
                global_step += 1
                self.metrics["step"] = global_step
                
                # Logging
                if global_step % self.config["logging_steps"] == 0:
                    avg_loss = np.mean(epoch_losses[-self.config["logging_steps"]:]) if epoch_losses else 0.0
                    self.metrics["train_loss"].append(avg_loss)
                    
                    progress_bar.set_postfix({
                        "epoch": epoch + 1,
                        "loss": f"{avg_loss:.4f}"
                    })
                
                # Evaluation
                if global_step % self.config["eval_steps"] == 0:
                    eval_loss = self.evaluate(eval_dataset)
                    self.metrics["eval_loss"].append(eval_loss)
                    
                    print(f"\nStep {global_step}: Train Loss: {avg_loss:.4f}, Eval Loss: {eval_loss:.4f}")
                
                progress_bar.update(1)
                
                if global_step >= total_steps:
                    break
            
            avg_epoch_loss = np.mean(epoch_losses) if epoch_losses else 0.0
            print(f"\nEpoch {epoch + 1} completed. Average loss: {avg_epoch_loss:.4f}")
            
            if global_step >= total_steps:
                break
        
        progress_bar.close()
        print("Training completed!")
        
        return self.metrics

# ---------------------------------------------------------------------------
# Evaluation (notebook cell 19)
# ---------------------------------------------------------------------------
def comprehensive_tool_calling_evaluation(model, tokenizer, eval_data, tool_executor, config):
    """Comprehensive evaluation of tool calling capabilities."""
    print("Running comprehensive tool calling evaluation...")

    results = {
        "tool_call_accuracy": 0,
        "sequence_success_rate": 0,
        "tool_usage_distribution": defaultdict(int),
        "avg_tools_per_sequence": 0,
        "successful_executions": 0,
        "sample_outputs": []
    }

    # Test scenarios that require different tool calling patterns
    test_scenarios = [
        "Help me understand how user authentication works in this Flask application",
        "There's a bug in the API endpoints, help me find where the error handling is failing",
        "I need to add input validation to the user registration, show me how it's currently implemented",
        "Analyze the database models and their relationships in this project",
        "Find all the test files and check what functionality they cover"
    ]

    model.eval()

    successful_sequences = 0
    total_tools_used = 0
    total_sequences = len(test_scenarios)

    for i, scenario in enumerate(test_scenarios):
        print(f"\nTesting scenario {i+1}/{len(test_scenarios)}...")

        try:
            # Generate tool calling sequence
            tool_calls = generate_tool_sequence(model, tokenizer, scenario, tool_executor)
            
            if tool_calls:
                # Track tool usage
                for tool_call in tool_calls:
                    tool_name = tool_call.get("tool_name", "unknown")
                    results["tool_usage_distribution"][tool_name] += 1
                    total_tools_used += 1

                # Check if sequence was successful
                successful_tools = sum(1 for tc in tool_calls if tc.get("success", False))
                success_rate = successful_tools / len(tool_calls) if tool_calls else 0

                if success_rate >= 0.7:  # 70% success threshold
                    successful_sequences += 1
                    results["successful_executions"] += 1

                # Store sample for analysis
                results["sample_outputs"].append({
                    "scenario": scenario,
                    "tool_calls": tool_calls,
                    "success_rate": success_rate,
                    "num_tools": len(tool_calls)
                })

        except Exception as e:
            print(f"Error evaluating scenario {i}: {e}")
            results["sample_outputs"].append({
                "scenario": scenario,
                "tool_calls": [],
                "success_rate": 0.0,
                "num_tools": 0,
                "error": str(e)
            })

    # Calculate final metrics
    results["sequence_success_rate"] = successful_sequences / total_sequences
    results["avg_tools_per_sequence"] = total_tools_used / total_sequences if total_sequences > 0 else 0
    results["tool_call_accuracy"] = results["successful_executions"] / total_sequences

    model.train()

    print(f"\nTool Calling Evaluation Results:")
    print(f"  Sequence success rate: {results['sequence_success_rate']:.1%}")
    print(f"  Tool call accuracy: {results['tool_call_accuracy']:.1%}")
    print(f"  Average tools per sequence: {results['avg_tools_per_sequence']:.1f}")
    print(f"  Successful executions: {results['successful_executions']}/{total_sequences}")

    print(f"\nTool usage distribution:")
    for tool_name, count in sorted(results["tool_usage_distribution"].items()):
        print(f"  {tool_name}: {count}")

    return results


def generate_tool_sequence(model, tokenizer, scenario, tool_executor):
    """Generate a tool calling sequence for a given scenario."""
    # Create a prompt that encourages tool usage
    prompt = f"""You are a helpful coding assistant with access to development tools. When analyzing codebases, always use the available tools to explore and understand the code.

Available tools:
- list_directory: List contents of a directory
- search_files: Search for files containing specific content
- read_file: Read a single file's contents
- read_multiple_files: Read multiple files at once
- get_file_info: Get file metadata and information

User request: {scenario}

Let me analyze this step by step using the available tools:"""

    inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=1024).to(model.device)
    
    try:
        with torch.no_grad():
            outputs = model.generate(
                **inputs,
                max_new_tokens=512,
                temperature=0.3,
                do_sample=True,
                pad_token_id=tokenizer.eos_token_id,
                eos_token_id=tokenizer.eos_token_id,
                repetition_penalty=1.1
            )

        response = tokenizer.decode(outputs[0], skip_special_tokens=True)
        
        # Extract tool calls from response (simplified parsing)
        tool_calls = parse_tool_calls_from_response(response, tool_executor)
        
        return tool_calls
        
    except Exception as e:
        print(f"Error generating tool sequence: {e}")
        return []


def parse_tool_calls_from_response(response, tool_executor):
    """Parse tool calls from model response with support for all 7 tools."""
    import re
    import json
    
    tool_calls = []
    response_lower = response.lower()
    
    # 1. list_directory - Look for patterns indicating directory listing
    if any(pattern in response_lower for pattern in [
        "list_directory", "list directory", "ls ", "show files", "what files", 
        "explore directory", "browse folder", "show contents"
    ]):
        # Try to extract path from patterns like list_directory("path") or list_directory(path="...")
        path_match = re.search(r'list_directory\s*\(\s*["\']?([^"\')\s]+)["\']?\s*\)', response, re.IGNORECASE)
        if not path_match:
            path_match = re.search(r'path\s*=\s*["\']([^"\']+)["\']', response)
        
        path = path_match.group(1) if path_match else "."
        
        result = tool_executor.list_directory(path)
        tool_calls.append({
            "tool_name": "list_directory",
            "parameters": {"path": path},
            "result": result,
            "success": "error" not in result
        })
    
    # 2. search_files - Look for search patterns
    if any(pattern in response_lower for pattern in [
        "search_files", "search for", "find files", "grep", "look for", 
        "search code", "find code", "search in files"
    ]):
        # Extract search query
        query_match = re.search(r'search_files\s*\(\s*["\']([^"\']+)["\']', response, re.IGNORECASE)
        if not query_match:
            query_match = re.search(r'query\s*=\s*["\']([^"\']+)["\']', response)
        if not query_match:
            # Look for quoted text after search keywords
            query_match = re.search(r'(?:search|find|look)\s+(?:for\s+)?["\']([^"\']+)["\']', response, re.IGNORECASE)
        
        if query_match:
            query = query_match.group(1)
        else:
            # Default to common search terms based on context
            search_terms = ["user", "auth", "api", "model", "test", "error", "bug", "validation"]
            query = next((term for term in search_terms if term in response_lower), "main")
        
        # Extract file types
        file_types = [".py", ".js"]  # Default
        if "python" in response_lower:
            file_types = [".py"]
        elif "javascript" in response_lower or "js" in response_lower:
            file_types = [".js"]
        
        # Check for regex flag
        regex = "regex" in response_lower or "pattern" in response_lower
        
        result = tool_executor.search_files(query, file_types=file_types, regex=regex)
        tool_calls.append({
            "tool_name": "search_files",
            "parameters": {"query": query, "file_types": file_types, "regex": regex},
            "result": result,
            "success": "error" not in result
        })
    
    # 3. read_file - Look for single file reading
    if any(pattern in response_lower for pattern in [
        "read_file", "read file", "open file", "show file", "view file",
        "look at file", "examine file", "read the"
    ]) and "multiple" not in response_lower:
        # Extract file path
        path_match = re.search(r'read_file\s*\(\s*["\']([^"\']+)["\']', response, re.IGNORECASE)
        if not path_match:
            path_match = re.search(r'(?:read|open|view|show)\s+(?:file\s+)?["\']([^"\']+)["\']', response, re.IGNORECASE)
        if not path_match:
            # Look for common file names mentioned
            common_files = ["app.py", "main.py", "index.js", "server.js", "models.py", "utils.py", "test.py"]
            for file in common_files:
                if file in response_lower:
                    path_match = re.search(file, response, re.IGNORECASE)
                    break
        
        if path_match:
            path = path_match.group(1) if hasattr(path_match, 'group') and path_match.lastindex else path_match.group(0)
            result = tool_executor.read_file(path)
            tool_calls.append({
                "tool_name": "read_file",
                "parameters": {"path": path},
                "result": result,
                "success": "error" not in result
            })
    
    # 4. read_multiple_files - Look for multiple file reading
    if any(pattern in response_lower for pattern in [
        "read_multiple_files", "read multiple", "multiple files", "read files",
        "open multiple", "read all", "read several"
    ]):
        # Extract file paths
        paths = []
        
        # Look for array syntax
        array_match = re.search(r'\[\s*([^\]]+)\s*\]', response)
        if array_match:
            # Parse the array content
            array_content = array_match.group(1)
            paths = [p.strip().strip('"\'') for p in array_content.split(',')]
        else:
            # Look for multiple quoted strings
            paths = re.findall(r'["\']([^"\']+\.[a-z]+)["\']', response)
        
        if not paths:
            # Default to some common related files
            paths = ["models.py", "utils.py"]
        
        result = tool_executor.read_multiple_files(paths)
        tool_calls.append({
            "tool_name": "read_multiple_files",
            "parameters": {"paths": paths},
            "result": result,
            "success": "error" not in result
        })
    
    # 5. get_file_info - Look for file info requests
    if any(pattern in response_lower for pattern in [
        "get_file_info", "file info", "file information", "file metadata",
        "file details", "info about", "check file", "inspect file"
    ]):
        # Extract file path
        path_match = re.search(r'get_file_info\s*\(\s*["\']([^"\']+)["\']', response, re.IGNORECASE)
        if not path_match:
            path_match = re.search(r'(?:info|details|metadata)\s+(?:about|for|of)?\s*["\']([^"\']+)["\']', response, re.IGNORECASE)
        
        path = path_match.group(1) if path_match else "."
        
        result = tool_executor.get_file_info(path)
        tool_calls.append({
            "tool_name": "get_file_info",
            "parameters": {"path": path},
            "result": result,
            "success": "error" not in result
        })
    
    # 6. create_file - Look for file creation (only if not in safety mode)
    if any(pattern in response_lower for pattern in [
        "create_file", "create file", "new file", "make file", "write file",
        "create a file", "add file"
    ]):
        # Extract path and content
        path_match = re.search(r'create_file\s*\(\s*["\']([^"\']+)["\']', response, re.IGNORECASE)
        content_match = re.search(r'content\s*=\s*["\']([^"\']+)["\']', response)
        
        if path_match:
            path = path_match.group(1)
            content = content_match.group(1) if content_match else "# New file created by tool"
            
            result = tool_executor.create_file(path, content)
            tool_calls.append({
                "tool_name": "create_file",
                "parameters": {"path": path, "content": content},
                "result": result,
                "success": "error" not in result
            })
    
    # 7. edit_file - Look for file editing (only if not in safety mode)
    if any(pattern in response_lower for pattern in [
        "edit_file", "edit file", "modify file", "update file", "change file",
        "edit the", "modify the", "update the"
    ]):
        # Extract path and changes
        path_match = re.search(r'edit_file\s*\(\s*["\']([^"\']+)["\']', response, re.IGNORECASE)
        changes_match = re.search(r'changes\s*=\s*["\']([^"\']+)["\']', response)
        
        if path_match:
            path = path_match.group(1)
            changes = changes_match.group(1) if changes_match else "# Changes to be made"
            
            result = tool_executor.edit_file(path, changes)
            tool_calls.append({
                "tool_name": "edit_file",
                "parameters": {"path": path, "changes": changes},
                "result": result,
                "success": "error" not in result
            })
    
    # Advanced parsing: Look for JSON-like tool call format
    json_pattern = r'\{[^{}]*"(?:tool_name|function|name)"[^{}]*\}'
    json_matches = re.findall(json_pattern, response, re.DOTALL)
    
    for match in json_matches:
        try:
            tool_data = json.loads(match)
            tool_name = tool_data.get("tool_name") or tool_data.get("function") or tool_data.get("name")
            
            if tool_name and hasattr(tool_executor, tool_name):
                # Extract parameters
                params = tool_data.get("parameters", {})
                if not params and "arguments" in tool_data:
                    params = json.loads(tool_data["arguments"]) if isinstance(tool_data["arguments"], str) else tool_data["arguments"]
                
                # Execute the tool
                tool_method = getattr(tool_executor, tool_name)
                result = tool_method(**params)
                
                tool_calls.append({
                    "tool_name": tool_name,
                    "parameters": params,
                    "result": result,
                    "success": "error" not in result
                })
        except (json.JSONDecodeError, Exception):
            # Skip malformed JSON
            continue
    
    # Remove duplicates based on tool_name and parameters
    seen = set()
    unique_tool_calls = []
    for call in tool_calls:
        key = (call["tool_name"], json.dumps(call["parameters"], sort_keys=True))
        if key not in seen:
            seen.add(key)
            unique_tool_calls.append(call)
    
    return unique_tool_calls


# ---------------------------------------------------------------------------
# Script entry points
# ---------------------------------------------------------------------------
def build_tool_executor(args) -> "SafeToolExecutor":
    """Use --repo-path if given, else create the notebook's sample codebases."""
    if args.repo_path:
        repo = os.path.abspath(args.repo_path)
        if not os.path.isdir(repo):
            sys.exit(f"--repo-path does not exist or is not a directory: {repo}")
        print(f"Tool executor initialized with: {repo}")
        return SafeToolExecutor(repo, CONFIG["safety_mode"])

    codebase_dir = os.path.join(args.output_dir, "sample_codebases")
    print("Creating sample codebases for tool calling training...")
    sample_projects = SampleCodebaseGenerator(codebase_dir).create_all_sample_projects()
    for project in sample_projects:
        print(f"  {os.path.basename(project)}")
    if sample_projects:
        # As in the notebook, only the first project (flask-user-app) is used.
        default_project = sample_projects[0]
        print(f"Tool executor initialized with: {os.path.basename(default_project)}")
        return SafeToolExecutor(default_project, CONFIG["safety_mode"])
    temp_dir = tempfile.mkdtemp()
    print(f"Tool executor initialized with temp directory: {temp_dir}")
    return SafeToolExecutor(temp_dir, CONFIG["safety_mode"])


def generate_data(args, tool_executor) -> Tuple[List[Dict], List[Dict]]:
    """Generate (or load) train/eval tool calling data and save it as JSON."""
    _import_data_deps()
    _seed_everything(args.seed)

    # The notebook passes the FP16 base model and tokenizer here but the
    # generator never calls them, so None is passed instead.
    generator = ToolCallingDataGenerator(None, None, tool_executor, CONFIG)

    if args.use_hub_dataset:
        print(f"Loading dataset from HF Hub: {generator.dataset_name}")
        train_data, eval_data = generator.load_existing_dataset()
        if train_data is not None and eval_data is not None:
            return train_data, eval_data
        print("Falling back to local generation.")

    train_data = generator.generate_dataset(CONFIG["num_train_samples"], "train")
    eval_data = generator.generate_dataset(CONFIG["num_eval_samples"], "eval")

    data_dir = os.path.join(args.output_dir, "data")
    os.makedirs(data_dir, exist_ok=True)
    for name, rows in (("train.json", train_data), ("eval.json", eval_data)):
        with open(os.path.join(data_dir, name), "w") as f:
            json.dump(rows, f, indent=1, default=str)
    print(f"Saved data to {data_dir}")

    if args.push_dataset:
        generator.dataset_name = args.push_dataset
        generator.push_dataset_to_hf(train_data, eval_data)
    return train_data, eval_data


def load_tokenizer(model_name: str, cache_dir: str):
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(model_name, cache_dir=cache_dir, trust_remote_code=True)
    # Ensure we have a pad token
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    return tokenizer


def load_quantized_base(model_name: str, cache_dir: str):
    """4-bit NF4 base model, as in the notebook's load_training_model()."""
    from transformers import AutoModelForCausalLM, BitsAndBytesConfig
    quantization_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_compute_dtype=torch.float16,
        bnb_4bit_use_double_quant=True,
        bnb_4bit_quant_type="nf4",
    )
    return AutoModelForCausalLM.from_pretrained(
        model_name,
        attn_implementation="eager",
        quantization_config=quantization_config,
        device_map="auto",
        cache_dir=cache_dir,
        trust_remote_code=True,
    )


def train(args, train_data, eval_data):
    """Load INT4 base + LoRA and run the notebook's custom training loop."""
    _import_train_deps()
    _seed_everything(args.seed)
    from peft import LoraConfig, get_peft_model

    if not torch.cuda.is_available():
        print("WARNING: CUDA not available. bitsandbytes 4-bit loading needs a CUDA GPU.")

    tokenizer = load_tokenizer(CONFIG["model_name"], CONFIG["cache_dir"])

    # LoRA configuration optimized for tool calling
    lora_config = LoraConfig(
        r=CONFIG["lora_r"],
        lora_alpha=CONFIG["lora_alpha"],
        target_modules=CONFIG["target_modules"],
        lora_dropout=CONFIG["lora_dropout"],
        bias="none",
        task_type="CAUSAL_LM",
    )
    print("Loading training model (INT4 + LoRA)...")
    model = load_quantized_base(CONFIG["model_name"], CONFIG["cache_dir"])
    model = get_peft_model(model, lora_config)
    model.print_trainable_parameters()

    trainer = ToolCallingTrainer(model, tokenizer, CONFIG)
    training_metrics = trainer.train(train_data, eval_data)

    os.makedirs(args.output_dir, exist_ok=True)
    model.save_pretrained(args.output_dir)
    tokenizer.save_pretrained(args.output_dir)
    with open(os.path.join(args.output_dir, "training_metrics.json"), "w") as f:
        json.dump(training_metrics, f, indent=2)
    print(f"Adapter saved to: {args.output_dir}")
    return model, tokenizer, training_metrics


def load_adapter_for_eval(args):
    """Load INT4 base + saved adapter (used by --eval-only)."""
    _import_train_deps()
    from peft import PeftModel
    adapter = args.adapter or args.output_dir
    tokenizer = load_tokenizer(CONFIG["model_name"], CONFIG["cache_dir"])
    model = load_quantized_base(CONFIG["model_name"], CONFIG["cache_dir"])
    model = PeftModel.from_pretrained(model, adapter)
    print(f"Loaded adapter from {adapter}")
    return model, tokenizer


def evaluate(args, model, tokenizer, tool_executor, eval_data=None):
    """Run the notebook's 5-scenario tool calling evaluation and save results."""
    _import_train_deps()
    _seed_everything(args.seed)
    eval_results = comprehensive_tool_calling_evaluation(
        model, tokenizer, eval_data or [], tool_executor, CONFIG
    )
    clean = {
        "tool_call_accuracy": eval_results.get("tool_call_accuracy", 0.0),
        "sequence_success_rate": eval_results.get("sequence_success_rate", 0.0),
        "avg_tools_per_sequence": eval_results.get("avg_tools_per_sequence", 0.0),
        "successful_executions": eval_results.get("successful_executions", 0),
        "tool_usage_distribution": dict(eval_results.get("tool_usage_distribution", {})),
        "sample_outputs": [
            {
                "scenario": s["scenario"],
                "success_rate": s.get("success_rate", 0.0),
                "tool_calls": [
                    {"tool_name": tc.get("tool_name"), "parameters": tc.get("parameters"),
                     "success": tc.get("success", False)}
                    for tc in s.get("tool_calls", [])
                ],
            }
            for s in eval_results.get("sample_outputs", [])
        ],
        "config": CONFIG,
    }
    os.makedirs(args.output_dir, exist_ok=True)
    with open(os.path.join(args.output_dir, "evaluation_results.json"), "w") as f:
        json.dump(clean, f, indent=2, default=str)
    print(f"Evaluation results saved to {args.output_dir}/evaluation_results.json")
    return eval_results


def push_adapter(model, repo_id: str, eval_results: Optional[Dict], num_train: Optional[int]):
    """Push the adapter and a short model card (the notebook pushes to
    codelion/<model>-tool-calling-lora with a longer card)."""
    from huggingface_hub import upload_file
    print(f"Pushing adapter to HF Hub: {repo_id}")
    model.push_to_hub(repo_id, private=False)
    er = eval_results or {}
    card = f"""---
base_model: {CONFIG['model_name']}
tags:
- ellora
- lora
- tool-calling
- function-calling
- peft
library_name: peft
license: apache-2.0
---

# {repo_id}

Tool calling LoRA for {CONFIG['model_name']}, trained with Ellora recipe 3
(https://github.com/codelion/ellora).

- LoRA rank / alpha: {CONFIG['lora_r']} / {CONFIG['lora_alpha']}
- Training samples: {num_train if num_train is not None else 'N/A'}
- Sequence success rate (5 fixed scenarios): {er.get('sequence_success_rate', 0.0):.1%}
- Average tools per sequence: {er.get('avg_tools_per_sequence', 0.0):.1f}
"""
    path = os.path.join(tempfile.mkdtemp(), "README.md")
    with open(path, "w") as f:
        f.write(card)
    upload_file(path_or_fileobj=path, path_in_repo="README.md", repo_id=repo_id, repo_type="model")
    print(f"Pushed: https://huggingface.co/{repo_id}")


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="Ellora recipe 3: tool calling LoRA from real tool execution traces.")
    p.add_argument("--model", default=CONFIG["model_name"],
                   help="Base model id (default: %(default)s)")
    p.add_argument("--output-dir", default="./tool_calling_lora",
                   help="Where the adapter, data and results go (default: %(default)s)")
    p.add_argument("--cache-dir", default=CONFIG["cache_dir"])
    p.add_argument("--repo-path", default=None,
                   help="Code repository to run tools on. Default: the notebook's generated flask-user-app")
    p.add_argument("--num-samples", type=int, default=CONFIG["num_train_samples"],
                   help="Training scenarios to attempt (default: %(default)s)")
    p.add_argument("--num-eval-samples", type=int, default=CONFIG["num_eval_samples"],
                   help="Eval scenarios to attempt (default: %(default)s)")
    p.add_argument("--epochs", type=int, default=CONFIG["num_epochs"])
    p.add_argument("--max-steps", type=int, default=None,
                   help="Optional cap on micro-batches (not in the notebook)")
    p.add_argument("--batch-size", type=int, default=CONFIG["batch_size"])
    p.add_argument("--grad-accum", type=int, default=CONFIG["gradient_accumulation_steps"])
    p.add_argument("--lr", type=float, default=CONFIG["learning_rate"])
    p.add_argument("--max-length", type=int, default=CONFIG["max_query_length"],
                   help="Token truncation length for training text (default: %(default)s)")
    p.add_argument("--lora-r", type=int, default=CONFIG["lora_r"])
    p.add_argument("--lora-alpha", type=int, default=CONFIG["lora_alpha"])
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--use-hub-dataset", action="store_true",
                   help="Load codelion/<model>-magpie-tool-calling from the Hub instead of generating "
                        "(the notebook does this when the dataset exists)")
    p.add_argument("--generate-only", action="store_true", help="Only generate and save data")
    p.add_argument("--skip-eval", action="store_true")
    p.add_argument("--eval-only", action="store_true",
                   help="Skip data generation and training; evaluate --adapter (default: --output-dir)")
    p.add_argument("--adapter", default=None, help="Adapter path or Hub id for --eval-only")
    p.add_argument("--push-to-hub", default=None, metavar="REPO",
                   help="Push the trained adapter to this Hub repo (off by default)")
    p.add_argument("--push-dataset", default=None, metavar="REPO",
                   help="Push generated data to this Hub dataset repo (off by default)")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    CONFIG.update({
        "model_name": args.model,
        "cache_dir": args.cache_dir,
        "num_train_samples": args.num_samples,
        "num_eval_samples": args.num_eval_samples,
        "num_epochs": args.epochs,
        "max_steps": args.max_steps,
        "batch_size": args.batch_size,
        "gradient_accumulation_steps": args.grad_accum,
        "learning_rate": args.lr,
        "max_query_length": args.max_length,
        "lora_r": args.lora_r,
        "lora_alpha": args.lora_alpha,
    })
    os.makedirs(args.output_dir, exist_ok=True)
    tool_executor = build_tool_executor(args)

    if args.eval_only:
        model, tokenizer = load_adapter_for_eval(args)
        evaluate(args, model, tokenizer, tool_executor)
        return

    train_data, eval_data = generate_data(args, tool_executor)
    print(f"Training samples: {len(train_data)}  Evaluation samples: {len(eval_data)}")
    if args.generate_only:
        return
    if not train_data:
        sys.exit("No valid training samples were generated; check --repo-path and the quality thresholds.")

    model, tokenizer, _ = train(args, train_data, eval_data)
    eval_results = None
    if not args.skip_eval:
        eval_results = evaluate(args, model, tokenizer, tool_executor, eval_data)
    if args.push_to_hub:
        push_adapter(model, args.push_to_hub, eval_results, len(train_data))


if __name__ == "__main__":
    main()
