"""
AURIC ML Training Pipeline
TF-IDF + Logistic Regression intent classifier
"""

import os
import sys
import csv
import json

# Allow running from d:\AURIC
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from neural_engine.preprocessing import preprocess_batch
from neural_engine.dataset.intents_dataset import generate_dataset

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score
import joblib

# ── Paths ──────────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASET_DIR = os.path.join(BASE_DIR, "neural_engine", "dataset")
MODELS_DIR = os.path.join(BASE_DIR, "neural_engine", "models")
DATASET_CSV = os.path.join(DATASET_DIR, "intents_dataset.csv")
VECTORIZER_PATH = os.path.join(MODELS_DIR, "tfidf_vectorizer.joblib")
MODEL_PATH = os.path.join(MODELS_DIR, "intent_classifier.joblib")
REPORT_PATH = os.path.join(MODELS_DIR, "evaluation_report.txt")


def load_dataset(csv_path: str):
    """Load dataset from CSV, return (texts, labels)."""
    texts, labels = [], []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            texts.append(row["text"])
            labels.append(row["intent"])
    return texts, labels


def train():
    os.makedirs(MODELS_DIR, exist_ok=True)

    # ── 1. Generate / load dataset ─────────────────────────────────────────────
    print("=" * 60)
    print("AURIC Intent Classifier — Training Pipeline")
    print("=" * 60)

    if not os.path.exists(DATASET_CSV):
        print(f"\n[INFO] Dataset not found. Generating...")
        generate_dataset(DATASET_CSV)
    else:
        print(f"\n[INFO] Using existing dataset: {DATASET_CSV}")

    texts, labels = load_dataset(DATASET_CSV)
    print(f"[INFO] Loaded {len(texts)} examples across {len(set(labels))} intents")

    # ── 2. Preprocessing ───────────────────────────────────────────────────────
    print("\n[INFO] Preprocessing texts...")
    cleaned_texts = preprocess_batch(texts, remove_stopwords=True)

    # ── 3. Train / test split ──────────────────────────────────────────────────
    X_train, X_test, y_train, y_test = train_test_split(
        cleaned_texts, labels, test_size=0.20, random_state=42, stratify=labels
    )
    print(f"[INFO] Train size: {len(X_train)} | Test size: {len(X_test)}")

    # ── 4. TF-IDF Vectorizer ───────────────────────────────────────────────────
    print("\n[INFO] Fitting TF-IDF vectorizer (max_features=5000, ngram_range=(1,2))...")
    vectorizer = TfidfVectorizer(max_features=5000, ngram_range=(1, 2))
    X_train_vec = vectorizer.fit_transform(X_train)
    X_test_vec = vectorizer.transform(X_test)
    print(f"[INFO] Vocabulary size: {len(vectorizer.vocabulary_)}")

    # ── 5. Logistic Regression ─────────────────────────────────────────────────
    print("\n[INFO] Training Logistic Regression (max_iter=1000, C=1.0)...")
    model = LogisticRegression(max_iter=1000, C=1.0, random_state=42)
    model.fit(X_train_vec, y_train)
    print("[INFO] Training complete.")

    # ── 6. Evaluate ────────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("EVALUATION RESULTS")
    print("=" * 60)

    y_pred = model.predict(X_test_vec)
    accuracy = accuracy_score(y_test, y_pred)
    print(f"\nOverall Accuracy: {accuracy:.4f} ({accuracy * 100:.2f}%)")

    report = classification_report(y_test, y_pred, zero_division=0)
    print("\nClassification Report:")
    print(report)

    cm = confusion_matrix(y_test, y_pred, labels=model.classes_)
    print("Confusion Matrix (diagonal = correct predictions):")
    print(f"  Classes: {list(model.classes_)}")
    # Print diagonal (correct predictions per class)
    for i, cls in enumerate(model.classes_):
        correct = cm[i, i]
        total = cm[i, :].sum()
        print(f"  {cls}: {correct}/{total} correct")

    # ── 7. Save models ─────────────────────────────────────────────────────────
    print(f"\n[INFO] Saving vectorizer to: {VECTORIZER_PATH}")
    joblib.dump(vectorizer, VECTORIZER_PATH)

    print(f"[INFO] Saving model to: {MODEL_PATH}")
    joblib.dump(model, MODEL_PATH)

    # ── 8. Save evaluation report ──────────────────────────────────────────────
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write("AURIC Intent Classifier — Evaluation Report\n")
        f.write("=" * 60 + "\n\n")
        f.write(f"Dataset: {DATASET_CSV}\n")
        f.write(f"Total examples: {len(texts)}\n")
        f.write(f"Number of intents: {len(set(labels))}\n")
        f.write(f"Train size: {len(X_train)}\n")
        f.write(f"Test size: {len(X_test)}\n\n")
        f.write(f"Vectorizer: TfidfVectorizer(max_features=5000, ngram_range=(1,2))\n")
        f.write(f"Vocabulary size: {len(vectorizer.vocabulary_)}\n\n")
        f.write(f"Model: LogisticRegression(max_iter=1000, C=1.0)\n\n")
        f.write(f"Overall Accuracy: {accuracy:.4f} ({accuracy * 100:.2f}%)\n\n")
        f.write("Classification Report:\n")
        f.write(report + "\n")
        f.write("Confusion Matrix (per class):\n")
        for i, cls in enumerate(model.classes_):
            correct = cm[i, i]
            total = cm[i, :].sum()
            f.write(f"  {cls}: {correct}/{total} correct\n")

    print(f"[INFO] Evaluation report saved to: {REPORT_PATH}")
    print("\n[INFO] Training pipeline complete!")

    return {
        "accuracy": accuracy,
        "vectorizer_path": VECTORIZER_PATH,
        "model_path": MODEL_PATH,
        "report_path": REPORT_PATH,
        "train_size": len(X_train),
        "test_size": len(X_test),
    }


if __name__ == "__main__":
    result = train()
    print(f"\nSummary: {result}")
