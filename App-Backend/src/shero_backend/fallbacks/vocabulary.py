"""Load the single-word intent vocabulary from backend data."""

import json

from shero_backend.config.settings import DATA_DIR


def load_vocabulary() -> dict[str, set[str]]:
    """Read each intent's words as a set for fast local matching."""
    with (DATA_DIR / "dictionary.json").open(encoding="utf-8") as file:
        return {name: set(words) for name, words in json.load(file).items()}


INTENT_VOCABULARY = load_vocabulary()
COMPLAINTS = INTENT_VOCABULARY["complaints"]
GREETINGS = INTENT_VOCABULARY["greetings"]
