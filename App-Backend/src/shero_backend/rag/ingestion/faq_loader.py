import pandas as pd
from pathlib import Path
from shero_backend.config.settings import FAQ_CSV_PATH


def load_faq(file_path=FAQ_CSV_PATH):
    """
    Load and validate the FAQ dataset.
    """

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"FAQ CSV file not found: {file_path}"
        )

    df = pd.read_csv(file_path)

    if "question" not in df.columns or "answer" not in df.columns:
        raise ValueError(
            "CSV must contain question and answer columns"
        )

    if df.empty:
        raise ValueError("FAQ CSV is empty")

    return df