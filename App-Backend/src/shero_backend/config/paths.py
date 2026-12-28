"""Paths used by the database and CSV import scripts."""
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[3]
PROJECT_DIR = BACKEND_DIR.parent
DATA_DIR = BACKEND_DIR / "data"
INDEX_DIR = DATA_DIR / "faq_index"
DATABASE_PATH = DATA_DIR / "shero_support.db"
LEGACY_ORDERS_DATABASE_PATH = DATA_DIR / "orders.db"
ENV_PATH = PROJECT_DIR / ".env"
KNOWLEDGE_BASE_DIR = DATA_DIR / "knowledge_base"
USERS_CSV_PATH = KNOWLEDGE_BASE_DIR / "users.csv"
ORDERS_CSV_PATH = KNOWLEDGE_BASE_DIR / "orders.csv"
FAQ_CSV_PATH = KNOWLEDGE_BASE_DIR / "faq.csv"

CONVERSATIONS_CSV_PATH = KNOWLEDGE_BASE_DIR / "conversations.csv"
MESSAGES_CSV_PATH = KNOWLEDGE_BASE_DIR / "messages.csv"
TICKETS_CSV_PATH = KNOWLEDGE_BASE_DIR / "tickets.csv"
USER_SESSIONS_CSV_PATH = KNOWLEDGE_BASE_DIR / "user_sessions.csv"
