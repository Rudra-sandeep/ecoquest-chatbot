import json
import os
from datetime import datetime
from typing import Optional


def load_knowledge_base(path: str) -> dict:
    """Loads the JSON knowledge base from disk."""
    with open(path, "r") as f:
        return json.load(f)


def get_all_submodules(knowledge_base: dict) -> list:
    """Flattens all submodules from all modules into a single ordered list."""
    submodules = []
    for module in knowledge_base["modules"]:
        for sub in module["submodules"]:
            sub["module_title"] = module["module_title"]
            submodules.append(sub)
    return submodules


def get_progress_summary(current_index: int, total: int) -> str:
    """Returns a simple progress string."""
    percent = int((current_index / total) * 100)
    return f"Lesson {current_index} of {total} ({percent}% complete)"