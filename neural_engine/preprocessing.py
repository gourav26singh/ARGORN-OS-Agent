"""
AURIC Text Preprocessing Module
Lightweight text cleaning without NLTK — manual stop-word list.
"""

import re
import string

# Manual English stop-word list (common function words that add little semantic value)
STOP_WORDS = {
    "a", "an", "the", "and", "or", "but", "if", "in", "on", "at", "to",
    "for", "of", "with", "by", "from", "is", "it", "its", "as", "be",
    "was", "are", "were", "been", "being", "have", "has", "had", "do",
    "does", "did", "will", "would", "could", "should", "may", "might",
    "shall", "can", "that", "this", "these", "those", "i", "me", "my",
    "myself", "we", "our", "you", "your", "he", "him", "his", "she",
    "her", "they", "them", "their", "what", "which", "who", "whom",
    "when", "where", "why", "how", "all", "each", "every", "both",
    "few", "more", "most", "other", "some", "such", "no", "not", "only",
    "own", "same", "so", "than", "too", "very", "just", "s", "t",
    "don", "ain", "aren", "couldn", "didn", "doesn", "hadn", "hasn",
    "haven", "isn", "ll", "m", "o", "re", "ve", "won", "wouldn",
    "about", "above", "after", "again", "against", "am", "any", "because",
    "before", "between", "d", "during", "here", "into", "now", "once",
    "out", "over", "then", "there", "through", "under", "until", "up",
    "while", "also", "get", "got", "go", "going", "make", "made", "let",
    "need", "want", "like", "one", "two", "three",
}


def preprocess(text: str, remove_stopwords: bool = True) -> str:
    """
    Clean and normalize input text.

    Steps:
    1. Lowercase
    2. Remove punctuation
    3. Remove extra whitespace
    4. Optionally remove stop words

    Args:
        text: Raw input string
        remove_stopwords: Whether to filter stop words (default True)

    Returns:
        Cleaned string
    """
    if not isinstance(text, str):
        return ""

    # 1. Lowercase
    text = text.lower()

    # 2. Remove punctuation (keep alphanumeric and spaces)
    text = re.sub(r"[^\w\s]", " ", text)

    # 3. Remove extra whitespace
    text = re.sub(r"\s+", " ", text).strip()

    # 4. Remove stop words
    if remove_stopwords:
        tokens = text.split()
        tokens = [t for t in tokens if t not in STOP_WORDS]
        text = " ".join(tokens)

    return text


def preprocess_batch(texts: list, remove_stopwords: bool = True) -> list:
    """Preprocess a list of texts."""
    return [preprocess(t, remove_stopwords) for t in texts]


if __name__ == "__main__":
    samples = [
        "open chrome",
        "how much RAM am I using?",
        "What time is it?",
        "search google for python tutorials",
        "CLOSE this application NOW!",
    ]
    print("Preprocessing demo:")
    for s in samples:
        print(f"  Input : {s!r}")
        print(f"  Output: {preprocess(s)!r}")
        print()
