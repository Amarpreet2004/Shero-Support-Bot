import pandas as pd
from pathlib import Path
from typing import IO

from shero_backend.config.settings import FAQ_CSV_PATH


def load_faq(file_path: str | Path | IO[str] = FAQ_CSV_PATH):
    """Load an FAQ CSV from a path or an already-open text stream."""
    if hasattr(file_path, "read"):
        df = pd.read_csv(file_path)
    else:
        csv_path = Path(file_path)
        if not csv_path.exists():
            raise FileNotFoundError(f"FAQ CSV not found: {csv_path}")
        df = pd.read_csv(csv_path)

    required = {"faq_id", "question", "answer"}
    if not required.issubset(df.columns):
        raise ValueError("CSV must contain faq_id, question and answer")

    if df.empty:
        raise ValueError("FAQ CSV is empty")

    return df
