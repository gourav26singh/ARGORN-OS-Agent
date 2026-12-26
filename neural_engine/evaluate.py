"""
AURIC Standalone Evaluation Runner
Loads the trained model and prints detailed evaluation metrics.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import csv
from neural_engine.preprocessing import preprocess_batch

# ── Paths ──────────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASET_CSV = os.path.join(BASE_DIR, "neural_engine", "dataset", "intents_dataset.csv")
MODELS_DIR = os.path.join(BASE_DIR, "neural_engine", "models")
VECTORIZER_PATH = os.path.join(MODELS_DIR, "tfidf_vectorizer.joblib")
MODEL_PATH = os.path.join(MODELS_DIR, "intent_classifier.joblib")


def load_dataset(csv_path):
    texts, labels = [], []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            texts.append(row["text"])
            labels.append(row["intent"])
    return texts, labels


def evaluate():
    """Run full evaluation on the trained model."""
    try:
        import joblib
        from sklearn.metrics import (
            classification_report,
            confusion_matrix,
            accuracy_score,
        )
        from sklearn.model_selection import train_test_split
    except ImportError as e:
        print(f"[ERROR] Missing dependency: {e}")
        sys.exit(1)

    # Check model files
    for path in [VECTORIZER_PATH, MODEL_PATH]:
        if not os.path.exists(path):
            print(f"[ERROR] Not found: {path}")
            print("[INFO]  Run neural_engine/train.py first.")
            sys.exit(1)

    print("=" * 60)
    print("AURIC Intent Classifier — Standalone Evaluation")
    print("=" * 60)

    # Load models
    print("\n[INFO] Loading models...")
    vectorizer = joblib.load(VECTORIZER_PATH)
    model = joblib.load(MODEL_PATH)
    print("[INFO] Models loaded successfully.")

    # Load dataset
    print(f"\n[INFO] Loading dataset from: {DATASET_CSV}")
    texts, labels = load_dataset(DATASET_CSV)
    print(f"[INFO] {len(texts)} examples, {len(set(labels))} intents")

    # Reproduce the same train/test split
    cleaned = preprocess_batch(texts)
    _, X_test, _, y_test = train_test_split(
        cleaned, labels, test_size=0.20, random_state=42, stratify=labels
    )
    X_test_vec = vectorizer.transform(X_test)
    y_pred = model.predict(X_test_vec)
    y_proba = model.predict_proba(X_test_vec)

    accuracy = accuracy_score(y_test, y_pred)
    print(f"\nOverall Accuracy: {accuracy:.4f} ({accuracy * 100:.2f}%)")

    report = classification_report(y_test, y_pred, zero_division=0)
    print("\nClassification Report:")
    print(report)

    cm = confusion_matrix(y_test, y_pred, labels=model.classes_)
    print("Per-class correct predictions:")
    for i, cls in enumerate(model.classes_):
        correct = cm[i, i]
        total = cm[i, :].sum()
        pct = (correct / total * 100) if total > 0 else 0
        print(f"  {cls:<20} {correct}/{total} ({pct:.0f}%)")

    # Confidence distribution
    import numpy as np
    max_proba = y_proba.max(axis=1)
    print(f"\nConfidence Statistics:")
    print(f"  Mean:   {np.mean(max_proba):.4f}")
    print(f"  Median: {np.median(max_proba):.4f}")
    print(f"  Min:    {np.min(max_proba):.4f}")
    print(f"  Max:    {np.max(max_proba):.4f}")
    print(f"  < 0.65: {(max_proba < 0.65).sum()} samples would map to UNKNOWN")

    # Interactive prediction
    print("\n" + "=" * 60)
    print("Interactive Prediction (type 'quit' to exit)")
    print("=" * 60)
    while True:
        try:
            user_input = input("\nEnter text: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if user_input.lower() in ("quit", "exit", "q"):
            break
        if not user_input:
            continue

        from neural_engine.predict import predict, predict_top_k
        result = predict(user_input)
        top_k = predict_top_k(user_input, k=3)

        print(f"  Primary: {result['intent']} (confidence={result['confidence']:.4f})")
        print(f"  Low confidence: {result['low_confidence']}")
        print("  Top-3:")
        for item in top_k:
            print(f"    {item['intent']:<20} {item['confidence']:.4f}")


if __name__ == "__main__":
    evaluate()
