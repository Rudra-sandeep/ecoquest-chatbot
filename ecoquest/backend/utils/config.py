import os
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
ECOQUEST_DIR = BACKEND_DIR.parent
ROOT_DIR = ECOQUEST_DIR.parent

load_dotenv(ROOT_DIR / ".env")
load_dotenv()

def _first_existing_dir(candidates):
    for path in candidates:
        if path.exists():
            return path
    return candidates[0]

def _resolve_kb_dir():
    for candidate in [ECOQUEST_DIR / "knowledge_base", BACKEND_DIR / "knowledge_base"]:
        if candidate.exists() and any(candidate.glob("*_knowledge_base.json")):
            return candidate
    return ECOQUEST_DIR / "knowledge_base"

KB_DIR = _resolve_kb_dir()
DATA_DIR = _first_existing_dir([ECOQUEST_DIR / "data", BACKEND_DIR / "data"])

def is_api_configured():
    key = os.getenv("CHAT_AI_API_KEY", "")
    placeholders = {"", "your_api_key_here", "changeme", "replace_me"}
    return bool(key and key.strip() not in placeholders)

def get_database_url():
    if os.getenv("DATABASE_URL"):
        return os.getenv("DATABASE_URL")
    return f"sqlite:///{DATA_DIR / 'ecoquest.db'}"

def get_knowledge_base_path(topic: str) -> Path:
    return KB_DIR / f"{topic}_knowledge_base.json"


def get_supported_topics() -> list[str]:
    topics = []
    for file in KB_DIR.glob("*_knowledge_base.json"):
        name = file.name.replace("_knowledge_base.json", "").strip().lower()
        if name:
            topics.append(name)
    return sorted(set(topics))
