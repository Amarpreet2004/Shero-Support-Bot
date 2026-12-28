"""Keyword fallback for approved FAQ rows."""
import re


def keyword_search(query, df, top_k=3):
    words = set(re.findall(r"\w+", query.lower()))
    matches = []
    for row in df.to_dict("records"):
        tokens = set(re.findall(r"\w+", (row["question"] + " " + row["answer"]).lower()))
        score = len(words & tokens)
        if score:
            matches.append((score, row))
    return [row for _, row in sorted(matches, key=lambda item: item[0], reverse=True)[:top_k]]
