import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BASE_DIR.parent
load_dotenv(ROOT_DIR / ".env")

API_BASE_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
TOP_K = int(os.getenv("TOP_K", "5"))
COOKIE_SECRET_KEY = os.getenv("COOKIE_SECRET_KEY", "").strip()
COOKIE_NAME = "shero_auth_refresh"

ROLE_LABELS = {
    "user": "Customer",
    "customer": "Customer",
    "reviewer": "Reviewer",
    "admin": "Admin",
}

PORTAL_LABELS = {
    "customer": "Customer",
    "admin": "Admin",
    "reviewer": "Reviewer",
}
