
def dictionary_lookup(tokens: list[str], dictionary: dict) -> dict:
    """Find dictionary entries, skipping words immediately after a negation."""
    matches = {}
    negated = False
    for token in tokens:
        if token == "not":
            negated = True
        elif token in dictionary:
            if not negated:
                matches[token] = dictionary[token]
            negated = False
    return matches
