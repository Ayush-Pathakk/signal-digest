import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")
os.environ["CREWAI_TRACING_ENABLED"] = "false"
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_SCOUT_MODEL = os.getenv("GROQ_SCOUT_MODEL", "openai/gpt-oss-20b")
GROQ_EDITOR_MODEL = os.getenv("GROQ_EDITOR_MODEL", "openai/gpt-oss-120b")
GROQ_MODEL = GROQ_EDITOR_MODEL
GMAIL_USER = os.getenv("GMAIL_USER", "").strip()
GMAIL_APP_PASSWORD = "".join(os.getenv("GMAIL_APP_PASSWORD", "").split())
RECIPIENT_EMAIL = os.getenv("RECIPIENT_EMAIL", "").strip()

DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "newsroom.db"
DIGEST_PATH = ROOT / "web" / "public" / "digest.json"
CATEGORIES = ("global_tech", "global_business", "india", "watches")
HISTORY_DAYS = 30
MAX_AGE_HOURS = 720
MIN_SCORE = 70