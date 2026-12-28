import pandas as pd
from pathlib import Path

from shero_backend.config.settings import FAQ_CSV_PATH


def load_faq(file_path=FAQ_CSV_PATH):
    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"FAQ CSV not found: {file_path}")

    df = pd.read_csv(file_path)

    required = {"faq_id", "question", "answer"}
    if not required.issubset(df.columns):
        raise ValueError("CSV must contain faq_id, question and answer")

    if df.empty:
        raise ValueError("FAQ CSV is empty")

    return df