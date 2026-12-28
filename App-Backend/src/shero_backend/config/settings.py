"""Environment configuration loaded once from the project root .env file."""

import os
from dotenv import load_dotenv
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[3]
PROJECT_DIR = BACKEND_DIR.parent
DATA_DIR = BACKEND_DIR / "data"
INDEX_DIR = DATA_DIR / "faq_index"
CHROMA_DIR = INDEX_DIR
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

load_dotenv(ENV_PATH)
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
SUPPORT_LLM_MODEL = os.getenv("SUPPORT_LLM_MODEL", "gemini-3.5-flash-lite")

EMBEDDING_MODEL = "gemini-embedding-001"
COLLECTION_NAME = "shero-faq-gemini"
SEMANTIC_THRESHOLD = 0.40
KEYWORD_THRESHOLD = 0.20
TOP_K = 5
CHUNK_SIZE = 500
CHUNK_OVERLAP = 50