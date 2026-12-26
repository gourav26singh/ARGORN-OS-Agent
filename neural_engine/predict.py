"""
AURIC Intent Prediction Module
Lazy-loads the trained TF-IDF + Logistic Regression model once per session.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from neural_engine.preprocessing import preprocess

# ── Paths ──────────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR = os.path.join(BASE_DIR, "neural_engine", "models")
VECTORIZER_PATH = os.path.join(MODELS_DIR, "tfidf_vectorizer.joblib")
MODEL_PATH = os.path.join(MODELS_DIR, "intent_classifier.joblib")

# ── Default confidence threshold ───────────────────────────────────────────────
DEFAULT_THRESHOLD = 0.65

# ── Lazy-loaded singletons ─────────────────────────────────────────────────────
_vectorizer = None
_model = None
_model_loaded = False


def _load_models():
    """Load vectorizer and model from disk (once per session)."""
    global _vectorizer, _model, _model_loaded
    if _model_loaded:
        return True

    try:
        import joblib
    except ImportError:
        print("[ERROR] joblib not installed. Run: pip install joblib")
        return False

    if not os.path.exists(VECTORIZER_PATH):
        print(f"[ERROR] Vectorizer not found at: {VECTORIZER_PATH}")
        print("[INFO]  Run neural_engine/train.py first to train the model.")
        return False

    if not os.path.exists(MODEL_PATH):
        print(f"[ERROR] Model not found at: {MODEL_PATH}")
        print("[INFO]  Run neural_engine/train.py first to train the model.")
        return False

    try:
        _vectorizer = joblib.load(VECTORIZER_PATH)
        _model = joblib.load(MODEL_PATH)
        _model_loaded = True
        return True
    except Exception as e:
        print(f"[ERROR] Failed to load models: {e}")
        return False


def predict(text: str, threshold: float = DEFAULT_THRESHOLD) -> dict:
    """
    Predict the intent of the given text.

    Args:
        text: Raw user input string
        threshold: Minimum confidence to accept a prediction (default 0.65)

    Returns:
        dict with keys:
            - intent (str): Predicted intent label
            - confidence (float): Model confidence (0.0–1.0)
            - text (str): Original input text
            - low_confidence (bool): True if confidence < threshold
            - model_available (bool): False if model files not found
    """
    if not _load_models():
        return {
            "intent": "UNKNOWN",
            "confidence": 0.0,
            "text": text,
            "low_confidence": True,
            "model_available": False,
        }

    cleaned = preprocess(text, remove_stopwords=True)

    try:
        vec = _vectorizer.transform([cleaned])
        proba = _model.predict_proba(vec)[0]
        max_idx = proba.argmax()
        confidence = float(proba[max_idx])
        raw_intent = _model.classes_[max_idx]

        low_confidence = confidence < threshold
        intent = "UNKNOWN" if low_confidence else raw_intent

        return {
            "intent": intent,
            "confidence": round(confidence, 4),
            "text": text,
            "low_confidence": low_confidence,
            "model_available": True,
        }

    except Exception as e:
        return {
            "intent": "UNKNOWN",
            "confidence": 0.0,
            "text": text,
            "low_confidence": True,
            "model_available": True,
            "error": str(e),
        }


def predict_top_k(text: str, k: int = 3) -> list:
    """
    Return top-k intent predictions with their confidences.

    Args:
        text: Raw user input
        k: Number of top predictions to return

    Returns:
        List of dicts [{intent, confidence}, ...] sorted by confidence desc
    """
    if not _load_models():
        return [{"intent": "UNKNOWN", "confidence": 0.0}]

    cleaned = preprocess(text, remove_stopwords=True)
    vec = _vectorizer.transform([cleaned])
    proba = _model.predict_proba(vec)[0]
    top_indices = proba.argsort()[::-1][:k]

    return [
        {"intent": _model.classes_[i], "confidence": round(float(proba[i]), 4)}
        for i in top_indices
    ]


if __name__ == "__main__":
    test_inputs = [
        "open chrome",
        "check my RAM",
        "what time is it",
        "exit AURIC",
        "asdfghj",
        "find my resume",
        "delete that file",
        "how much disk space do I have",
    ]
    print("AURIC Prediction Demo")
    print("=" * 50)
    for t in test_inputs:
        result = predict(t)
        flag = " [LOW CONF]" if result["low_confidence"] else ""
        print(f"  Input: {t!r}")
        print(f"  → {result['intent']} (conf={result['confidence']:.4f}){flag}")
        print()
