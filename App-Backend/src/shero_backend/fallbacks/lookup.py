
def dictionary_lookup(tokens: str, dictionary: dict) -> dict:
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