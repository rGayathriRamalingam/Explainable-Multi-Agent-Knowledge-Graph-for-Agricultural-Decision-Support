"""
NER model extraction + normalization helpers.
Uses deployed NER model API by default.
"""

import re
from typing import Dict, List
import httpx

from app.config import settings
from app.utils.logger import get_logger

logger = get_logger(__name__)

_ner_service_ready = None

# Common aliases/transliterations -> canonical names.
_ALIAS_MAP = {
    "paddy": "rice",
    "nel": "rice",
    "nellu": "rice",
    "arisi": "rice",
    "godhumai": "wheat",
    "gehu": "wheat",
    "makka": "maize",
    "cholam": "maize",
    "makkacholam": "maize",
    "karumbu": "sugarcane",
    "paruthi": "cotton",
    "mirchi": "chilli",
    "mirch": "chilli",
    "urulai": "potato",
    "kizhangu": "potato",
    "tamizh nadu": "tamil nadu",
    "tn": "tamil nadu",
}

_LABEL_TO_ENTITY_KEY = {
    "CROP": "crops",
    "DISEASE": "diseases",
    "PEST": "pests",
    "LOCATION": "locations",
    "SOIL": "soils",
    "SCHEME": "schemes",
    "SEASON": "seasons",
    "TREATMENT": "treatments",
}


def _normalize_text(value: str) -> str:
    s = value.strip().lower()
    s = re.sub(r"\s+", " ", s)
    return _ALIAS_MAP.get(s, s)


def _to_title_if_ascii(value: str) -> str:
    # Keep non-latin scripts unchanged.
    if all(ord(ch) < 128 for ch in value):
        return value.title()
    return value


def _get_ner_pipeline():
    global _ner_service_ready

    if _ner_service_ready is not None:
        return _ner_service_ready

    if not settings.NER_ENABLED:
        logger.info("NER model extraction disabled via settings")
        return None

    base_url = settings.NER_API_URL.rstrip("/")
    if not base_url:
        logger.warning("NER_API_URL is not configured")
        return None

    try:
        timeout = float(settings.MODEL_API_TIMEOUT_SECONDS)
        response = httpx.get(f"{base_url}/", timeout=timeout)
        response.raise_for_status()
        _ner_service_ready = True
        logger.info("NER API reachable", ner_api_url=base_url)
    except Exception as e:
        logger.warning(f"Failed to reach NER API: {e}")
        _ner_service_ready = None

    return _ner_service_ready


def _normalize_label(label: str) -> str:
    # Supports labels like B-CROP / I-CROP / CROP.
    return label.split("-")[-1].upper()


def extract_entities_with_ner_model(text: str) -> Dict[str, List[str]]:
    """Extract entities from text using fine-tuned NER model (if available)."""
    entities: Dict[str, List[str]] = {
        "locations": [],
        "crops": [],
        "pests": [],
        "diseases": [],
        "schemes": [],
        "soils": [],
        "seasons": [],
        "treatments": [],
    }

    ner = _get_ner_pipeline()
    if ner is None:
        return entities

    try:
        base_url = settings.NER_API_URL.rstrip("/")
        timeout = float(settings.MODEL_API_TIMEOUT_SECONDS)
        response = httpx.post(
            f"{base_url}/predict",
            json={"text": text},
            timeout=timeout,
        )
        response.raise_for_status()
        payload = response.json() if response.content else {}
        preds = payload.get("entities", []) if isinstance(payload, dict) else []
    except Exception as e:
        logger.warning(f"NER inference failed: {e}")
        return entities

    threshold = float(settings.NER_SCORE_THRESHOLD)
    for p in preds:
        score = float(p.get("score", 0.0))
        if score < threshold:
            continue

        raw_label = str(p.get("label", p.get("entity_group", p.get("entity", ""))))
        label = _normalize_label(raw_label)
        key = _LABEL_TO_ENTITY_KEY.get(label)
        if not key:
            continue

        raw_text = str(p.get("text", p.get("word", ""))).replace("##", "").strip()
        if not raw_text:
            continue

        normalized = _normalize_text(raw_text)
        if not normalized:
            continue

        final_text = _to_title_if_ascii(normalized)
        if final_text not in entities[key]:
            entities[key].append(final_text)

    return entities


def merge_entity_candidates(
    ner_entities: Dict[str, List[str]],
    semantic_entities: Dict[str, List[str]],
    max_per_type: int = 4,
) -> Dict[str, List[str]]:
    """Merge NER + semantic entities, prioritizing NER and de-duplicating by normalized text."""
    out: Dict[str, List[str]] = {}
    all_keys = set(ner_entities.keys()) | set(semantic_entities.keys())

    for key in all_keys:
        merged = []
        seen = set()

        for value in (ner_entities.get(key, []) + semantic_entities.get(key, [])):
            norm = _normalize_text(str(value))
            if not norm:
                continue
            if norm in seen:
                continue
            seen.add(norm)
            merged.append(value)
            if len(merged) >= max_per_type:
                break

        if merged:
            out[key] = merged

    return out
