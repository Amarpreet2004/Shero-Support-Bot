import spacy
import re
import unicodedata

nlp = spacy.load("en_core_web_sm")

# Preserve negations as they can change the meaning of a sentence
NEGATIONS = {
    "no", "not", "never", "none", "neither", "nor", "without",
    "nothing", "nobody", "noone", "nowhere", "cannot", "cant", "can't",
    "dont", "don't", "doesnt", "doesn't", "didnt", "didn't",
    "wont", "won't", "wouldnt", "wouldn't", "couldnt", "couldn't",
    "shouldnt", "shouldn't", "isnt", "isn't", "arent", "aren't",
    "wasnt", "wasn't", "werent", "weren't", "hasnt", "hasn't",
    "havent", "haven't", "hadnt", "hadn't", "mustnt", "mustn't",
    "neednt", "needn't", "aint", "ain't", "n't",
}

def preprocess(text: str) -> list[str]:

    # Unicode normalization
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("’", "'")

    # Remove URLs
    text = re.sub(r"https?://\S+|www\.\S+", "", text)

    # Remove HTML tags
    text = re.sub(r"<[^>]+>", "", text)

    # Remove extra whitespace
    text = re.sub(r"\s+", " ", text).strip()

    # Tokenization and POS tagging
    doc = nlp(text)

    tokens = []

    for token in doc:

        # Remove punctuation, numbers and special characters
        if not token.is_alpha and token.text.lower() not in NEGATIONS:
            continue

        # Remove stop words except negations
        if token.is_stop and token.text.lower() not in NEGATIONS:
            continue

        # Lemmatization and lowercase conversion
        lemma = token.lemma_.lower()
        if token.text.lower() in NEGATIONS:
            lemma = "not"

        tokens.append(lemma)

    return tokens




