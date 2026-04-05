"""
Configuration loaded from environment variables.
All secrets and external URLs live here – never hardcode in agents or services.
"""
import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings

# Load .env from project root (parent of backend/) when running from backend/
_root = Path(__file__).resolve().parent.parent.parent
load_dotenv(_root / ".env")
load_dotenv(_root / "backend" / ".env")


class Settings(BaseSettings):
    """App settings from .env."""

    # Neo4j AuraDB
    NEO4J_URI: str = "neo4j+s://localhost:7687"
    NEO4J_USERNAME: str = "neo4j"
    NEO4J_PASSWORD: str = ""
    NEO4J_DATABASE: str = "neo4j"

    # Weather API (indianapi.in)
    WEATHER_API_KEY: str = ""
    WEATHER_BASE_URL: str = "https://weather.indianapi.in"

    # Gemini API
    GEMINI_API_KEY: str = ""

    # Intent classifier – path to fine-tuned mBERT (e.g. ./intent_model)
    INTENT_MODEL_PATH: str = "./intent_model"
    INTENT_API_URL: str = "https://ritudev-intent-model.hf.space"

    # NER model path (root-level folder, e.g. ./ner)
    NER_MODEL_PATH: str = "./ner"
    NER_API_URL: str = "https://ritudev-ner.hf.space"
    NER_ENABLED: bool = True
    NER_SCORE_THRESHOLD: float = 0.55
    MODEL_API_TIMEOUT_SECONDS: float = 20.0

    # Embedding model API (used for entity extraction/linking; avoids local inference)
    EMBEDDING_API_ENABLED: bool = True
    EMBEDDING_MODEL_ID: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    EMBEDDING_API_URL: str = ""

    # Entity linking threshold (cosine similarity)
    ENTITY_LINK_MIN_SIMILARITY: float = 0.45

    # Intent confidence threshold
    INTENT_CONFIDENCE_THRESHOLD: float = 0.75

    # Logging
    LOG_LEVEL: str = "INFO"

    # Rate limiting
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_PER_MINUTE: int = 60

    # Security
    MAX_QUERY_LENGTH: int = 1000

    # JWT Authentication
    JWT_SECRET_KEY: str = "agri-kg-ir-change-this-secret-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours

    # Performance budgets (seconds)
    RESPONSE_DEADLINE_SECONDS: float = 22.0
    QWEN_CALL_TIMEOUT_SECONDS: float = 12.0

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"  # Ignore extra fields from .env


def get_intent_model_path() -> Path:
    """Resolve intent model path relative to project root or backend root."""
    raw = os.getenv("INTENT_MODEL_PATH", "./intent_model")
    p = Path(raw)
    if not p.is_absolute():
        # Assume project root is parent of backend/
        backend_root = Path(__file__).resolve().parent.parent.parent
        p = (backend_root / raw).resolve()
    return p


def get_ner_model_path() -> Path:
    """Resolve NER model path relative to project root or backend root."""
    raw = os.getenv("NER_MODEL_PATH", "./ner")
    p = Path(raw)
    if not p.is_absolute():
        # Assume project root is parent of backend/
        backend_root = Path(__file__).resolve().parent.parent.parent
        p = (backend_root / raw).resolve()
    return p


settings = Settings()
