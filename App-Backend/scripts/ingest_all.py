"""Compatibility entry point for the transactional data/scripts ingester."""

from pathlib import Path
from runpy import run_path

_canonical = run_path(str(Path(__file__).resolve().parents[1] / "data" / "scripts" / "ingest_all.py"))
import_table = _canonical["import_table"]
import_users = _canonical["import_users"]
import_orders = _canonical["import_orders"]
import_conversations = _canonical["import_conversations"]
import_messages = _canonical["import_messages"]
import_tickets = _canonical["import_tickets"]
import_user_sessions = _canonical["import_user_sessions"]
ingest_all = _canonical["ingest_all"]


if __name__ == "__main__":
    for name, count in ingest_all().items():
        print(f"{name}: {count}")
