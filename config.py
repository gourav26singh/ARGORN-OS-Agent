"""
AURIC - Application Configuration
Supports both module-level attributes and Config class instance.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# Try loading python-dotenv if available, else parse .env manually
try:
    from dotenv import load_dotenv
    _env_path = BASE_DIR / ".env"
    load_dotenv(dotenv_path=_env_path, override=False)
except ImportError:
    _env_path = BASE_DIR / ".env"
    if _env_path.exists():
        with open(_env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip('"').strip("'")
                    if k not in os.environ:
                        os.environ[k] = v


class Config:
    # Root Paths
    BASE_DIR = BASE_DIR
    DATA_DIR = BASE_DIR / "neural_engine" / "dataset"
    MODELS_DIR = BASE_DIR / "neural_engine" / "models"
    MEMORY_DIR = BASE_DIR / "memory"
    LOG_DIR = BASE_DIR / "logs"

    # AI Providers
    PRIMARY_PROVIDER = os.getenv("AURIC_PRIMARY_PROVIDER", "groq")
    FALLBACK_PROVIDER = os.getenv("AURIC_FALLBACK_PROVIDER", "gemini")
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

    # ML Settings
    # With 18 classes, softmax probabilities are ~0.05 baseline; threshold of 0.20
    # means the top prediction is at least 4x more confident than random.
    CONFIDENCE_THRESHOLD = float(os.getenv("AURIC_CONFIDENCE_THRESHOLD", "0.20"))
    MODEL_PATH = BASE_DIR / "neural_engine" / "models" / "intent_classifier.joblib"
    VECTORIZER_PATH = BASE_DIR / "neural_engine" / "models" / "tfidf_vectorizer.joblib"

    # Database
    # MySQL only. Credentials are read lazily by database.settings.
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_NAME = os.getenv("DB_NAME", "auric_db")
    DB_USER = os.getenv("DB_USER", "auric_user")

    # Security
    ALLOWED_DIRS = [
        d.strip() for d in os.getenv("AURIC_ALLOWED_DIRS", r"C:\Users,D:\\").split(",") if d.strip()
    ]

    # App Settings
    DEBUG = os.getenv("AURIC_DEBUG", "false").lower() == "true"
    LOG_LEVEL = os.getenv("AURIC_LOG_LEVEL", "INFO").upper()
    MESSAGING_DRY_RUN = os.getenv("ARGORN_MESSAGING_DRY_RUN", "false").lower() == "true"

    # Voice
    VOICE_ENABLED = os.getenv("AURIC_VOICE_ENABLED", "true").lower() == "true"
    VOICE_RATE = int(os.getenv("AURIC_VOICE_RATE", "175"))  # words per minute
    VOICE_VOLUME = float(os.getenv("AURIC_VOICE_VOLUME", "0.9"))
    _voice_mic = os.getenv("AURIC_VOICE_MIC_DEVICE", "").strip()
    VOICE_MIC_DEVICE = int(_voice_mic) if _voice_mic else None

    # App Metadata
    APP_NAME = "ARGORN"
    APP_VERSION = "0.2.0"
    APP_DESCRIPTION = (
        "ARGORN — Autonomous Reasoning, Guidance, Orchestration & Response Network\n"
        "A free, open-source AI desktop assistant."
    )


config = Config()

# Ensure runtime directories exist
for _dir in (Config.DATA_DIR, Config.MODELS_DIR, Config.MEMORY_DIR, Config.LOG_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

# Module-level aliases for backwards/inter-module compatibility
PRIMARY_PROVIDER = Config.PRIMARY_PROVIDER
FALLBACK_PROVIDER = Config.FALLBACK_PROVIDER
GROQ_API_KEY = Config.GROQ_API_KEY
GEMINI_API_KEY = Config.GEMINI_API_KEY
CONFIDENCE_THRESHOLD = Config.CONFIDENCE_THRESHOLD
MODEL_PATH = Config.MODEL_PATH
VECTORIZER_PATH = Config.VECTORIZER_PATH
ALLOWED_DIRS = Config.ALLOWED_DIRS
DEBUG = Config.DEBUG
LOG_LEVEL = Config.LOG_LEVEL
VOICE_ENABLED = Config.VOICE_ENABLED
VOICE_RATE = Config.VOICE_RATE
VOICE_VOLUME = Config.VOICE_VOLUME
VOICE_MIC_DEVICE = Config.VOICE_MIC_DEVICE
DATA_DIR = Config.DATA_DIR
MODELS_DIR = Config.MODELS_DIR
MEMORY_DIR = Config.MEMORY_DIR
LOG_DIR = Config.LOG_DIR
APP_NAME = Config.APP_NAME
APP_VERSION = Config.APP_VERSION
APP_DESCRIPTION = Config.APP_DESCRIPTION
