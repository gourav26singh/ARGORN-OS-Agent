"""
core/fuzzy_corrector.py
Phonetic & fuzzy correction for mispronounced voice commands (English & Hinglish).
"""

import difflib
import re
from typing import Dict

# Phonetic / common STT misrecognition replacements (case-insensitive)
_PHRASE_CORRECTIONS: Dict[str, str] = {
    "chat gpt": "chatgpt",
    "chet gpt": "chatgpt",
    "chat jpt": "chatgpt",
    "chad gpt": "chatgpt",
    "claude ai": "claude",
    "cloud ai": "claude",
    "clod ai": "claude",
    "claud ai": "claude",
    "claud": "claude",
    "ms store": "microsoft store",
    "m s store": "microsoft store",
    "microsoft stor": "microsoft store",
    "instragm": "instagram",
    "instgram": "instagram",
    "insta gram": "instagram",
    "what'sapp": "whatsapp",
    "whats app": "whatsapp",
    "watsap": "whatsapp",
    "whatsup": "whatsapp",
    "crome": "chrome",
    "chrom": "chrome",
    "googel": "google",
    "youtub": "youtube",
    "you tube": "youtube",
    "git hub": "github",
    "linked in": "linkedin",
    "vs code": "vscode",
    "v s code": "vscode",
    "argen": "argorn",
    "argron": "argorn",
    "argon": "argorn",
    "aragon": "argorn",
}

_KNOWN_VOCAB = (
    "chatgpt", "claude", "gemini", "perplexity", "youtube", "google",
    "instagram", "whatsapp", "github", "linkedin", "netflix", "spotify",
    "wikipedia", "amazon", "flipkart", "facebook", "reddit", "gmail",
    "outlook", "chrome", "edge", "firefox", "brave", "vscode",
    "notepad", "calculator", "explorer", "settings", "store", "microsoft",
    "folder", "directory", "drive", "open", "close", "play", "search",
)


def normalize_voice_command(text: str) -> str:
    """
    Normalize common STT mispronunciations and spacing quirks
    while preserving file paths, URLs, and song names.
    """
    if not text or not text.strip():
        return text

    result = text.strip()
    # Don't mangle explicit Windows file paths
    if re.search(r"[a-zA-Z]:\\", result):
        return result

    # Apply multi-word phonetic corrections first
    for wrong, right in sorted(_PHRASE_CORRECTIONS.items(), key=lambda kv: len(kv[0]), reverse=True):
        result = re.sub(rf"\b{re.escape(wrong)}\b", right, result, flags=re.IGNORECASE)

    # Fuzzy-correct single misspelled command/target tokens (length >= 5)
    # without altering URLs or song titles after "play"
    if not re.search(r"\b(?:play|chalao|bajao|sunao)\b", result, re.IGNORECASE):
        tokens = result.split()
        fixed_tokens = []
        for tok in tokens:
            stripped = tok.strip(".,!?\"'")
            low = stripped.lower()
            if (
                len(low) >= 5
                and "." not in low
                and low not in _KNOWN_VOCAB
                and low.isalpha()
            ):
                matches = difflib.get_close_matches(low, _KNOWN_VOCAB, n=1, cutoff=0.80)
                if matches:
                    tok = tok.replace(stripped, matches[0])
            fixed_tokens.append(tok)
        result = " ".join(fixed_tokens)

    return result
