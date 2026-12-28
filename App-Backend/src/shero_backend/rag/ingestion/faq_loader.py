import pandas as pd
from pathlib import Path
from shero_backend.config.paths import FAQ_CSV_PATH


def load_faq(file_path=FAQ_CSV_PATH):
    if not Path(file_path).exists():
        raise FileNotFoundError("FAQ CSV file not found")

    df = pd.read_csv(file_path)

    if "question" not in df.columns or "answer" not in df.columns:
        raise ValueError("CSV must contain question and answer columns")

    if df.empty:
        raise ValueError("FAQ CSV is empty")

    return df


def validate_faq_csv(file_path):
    df = load_faq(file_path).copy()
    if "faq_id" not in df.columns:
        raise ValueError("CSV must contain faq_id")
    for column in ("faq_id", "question", "answer"):
        if df[column].isna().any() or df[column].astype(str).str.strip().eq("").any():
            raise ValueError(f"Missing {column}")
        df[column] = df[column].astype(str).str.strip()
    if df["faq_id"].duplicated().any():
        raise ValueError("Duplicate FAQ IDs")
    return df
