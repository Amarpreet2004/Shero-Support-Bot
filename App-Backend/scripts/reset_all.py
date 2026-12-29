"""Compatibility entry point for the data/scripts database reset."""

from pathlib import Path
from runpy import run_path

_canonical = run_path(str(Path(__file__).resolve().parents[1] / "data" / "scripts" / "reset_all.py"))
reset_all = _canonical["reset_all"]


if __name__ == "__main__":
    reset_all()
