"""Intent classification via deployed intent model API."""

from typing import Tuple

import httpx

from app.config import settings
from app.utils.logger import get_logger

logger = get_logger(__name__)


# Map model logit indices to intent labels.
# If your fine-tuned model has id2label in config.json, we use that; else this fallback.
INTENT_LABELS = [
    "CONTRASTIVE",
    "COUNTERFACTUAL",
    "CROP_CONFLICT",
    "DIAGNOSIS",
    "RISK_ASSESSMENT",
    "SCHEME_LOOKUP",
    "SUITABILITY",
    "TREATMENT",
    "WHAT_IF",
    "YIELD_QUERY",
    "OUT_OF_SCOPE",  # 11th intent for non-agricultural queries
]

def _normalize_intent(intent: str) -> str:
    candidate = (intent or "").strip().upper()
    return candidate if candidate in INTENT_LABELS else "OUT_OF_SCOPE"


def classify_intent(text: str) -> Tuple[str, float]:
    """
    Returns (intent, confidence).
    Confidence is internal only – never shown to user.
    """
    query = (text or "").strip()
    if not query:
        return "OUT_OF_SCOPE", 0.0

    base_url = settings.INTENT_API_URL.rstrip("/")
    endpoint = f"{base_url}/predict"
    timeout = float(settings.MODEL_API_TIMEOUT_SECONDS)

    try:
        response = httpx.post(endpoint, json={"text": query}, timeout=timeout)
        response.raise_for_status()
        payload = response.json() if response.content else {}

        intent = _normalize_intent(str(payload.get("intent", "OUT_OF_SCOPE")))
        confidence = float(payload.get("confidence", 0.0) or 0.0)
        return intent, confidence
    except Exception as e:
        logger.warning("Intent API call failed; defaulting to OUT_OF_SCOPE", error=str(e))
        return "OUT_OF_SCOPE", 0.0
