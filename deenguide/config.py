import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
STORAGE_DIR = Path(os.getenv("STORAGE_DIR", ROOT / "storage"))
CHROMA_DIR = STORAGE_DIR / "chroma"
CHAT_DB = STORAGE_DIR / "chat_checkpoints.sqlite"
ADMIN_DB = STORAGE_DIR / "admin_checkpoints.sqlite"
PENDING_FILE = STORAGE_DIR / "pending_reviews.json"

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
PRIMARY_MODEL = os.getenv("PRIMARY_MODEL", "gemini-2.5-flash")
FALLBACK_MODEL = os.getenv("FALLBACK_MODEL", "openai/gpt-4o-mini")
FALLBACK_PROVIDER = os.getenv("FALLBACK_PROVIDER", "openrouter")
SIMULATE_PRIMARY_FAILURE = os.getenv("SIMULATE_PRIMARY_FAILURE", "0") == "1"
REVIEWER_TOKEN = os.getenv("REVIEWER_TOKEN", "change-me")

COLLECTIONS = ("quran", "hadith", "reference_docs")
RETRIEVAL_K = 6          # per query, per collection
EVIDENCE_PER_COLLECTION = 3
MAX_RETRIEVAL_RETRIES = 1
MAX_UPLOAD_MB = 25

STORAGE_DIR.mkdir(parents=True, exist_ok=True)
