"""Build a separate FAQ index for evaluation."""

import argparse
from pathlib import Path

from shero_backend.config.settings import CHROMA_DIR, FAQ_CSV_PATH
from shero_backend.rag.ingestion.faq_pipeline import ingest_faq


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--index-dir", type=Path, required=True)
    parser.add_argument("--csv", type=Path, default=FAQ_CSV_PATH)
    args = parser.parse_args()
    if args.index_dir.resolve() == CHROMA_DIR.resolve():
        raise SystemExit("Choose a separate evaluation directory.")
    if args.index_dir.exists():
        raise SystemExit("Choose a new directory to avoid replacing an existing index.")
    result = ingest_faq(args.csv.read_text(encoding="utf-8-sig"), index_dir=args.index_dir)
    print(result)


if __name__ == "__main__":
    main()
