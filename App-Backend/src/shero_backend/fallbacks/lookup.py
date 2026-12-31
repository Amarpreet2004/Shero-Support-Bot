
def dictionary_lookup(tokens: list[str], dictionary: dict) -> dict[int, str]:
    """Keep each positive match by token position, including repeated words."""
    matches = {}
    negated = False
    for position, token in enumerate(tokens):
        if token == "not":
            negated = True
        elif token in dictionary:
            if not negated:
                matches[position] = token
            negated = False
    return matches
