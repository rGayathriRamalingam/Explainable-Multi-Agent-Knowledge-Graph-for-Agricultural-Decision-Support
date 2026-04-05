"""
Evaluates whether KG-retrieved data is relevant to the query and
selects the appropriate generation strategy for the LLM.
"""
from typing import Any, Dict, Tuple


def check_kg_relevance(intent: str, kg_data: Dict[str, Any]) -> Tuple[bool, str]:
    """
    Returns (is_relevant, reason).
    is_relevant=True  → LLM should use kg_data as grounding context.
    is_relevant=False → LLM should answer from general agricultural knowledge.
    """
    if not kg_data:
        return False, "empty KG result"

    intent_checks = {
        "DIAGNOSIS": lambda d: bool(
            (d.get("threats") or {}).get("diseases") or
            (d.get("threats") or {}).get("pests") or
            d.get("crop")
        ),
        "RISK_ASSESSMENT": lambda d: bool(
            (d.get("disease_risk") or {}).get("diseases") or
            (d.get("pest") or {}).get("pests")
        ),
        "TREATMENT": lambda d: bool(
            (d.get("disease_treatments") or {}).get("treatments") or
            (d.get("pest_treatments") or {}).get("treatments")
        ),
        "SUITABILITY": lambda d: bool(d.get("suitable_crops")),
        "CONTRASTIVE": lambda d: bool(d.get("comparison")),
        "YIELD_QUERY": lambda d: bool(d.get("crops")),
        "SCHEME_LOOKUP": lambda d: bool(d.get("schemes")),
        "CROP_CONFLICT": lambda d: bool(
            d.get("conflicts") or
            (isinstance(d.get("crop"), dict) and d["crop"].get("crops"))
        ),
        "COUNTERFACTUAL": lambda d: bool(
            isinstance(d.get("crop"), dict) and d["crop"].get("crops")
        ),
        "WHAT_IF": lambda d: bool(
            isinstance(d.get("crop"), dict) and d["crop"].get("crops")
        ),
    }

    checker = intent_checks.get(intent)
    if checker is None:
        has_anything = any(bool(v) for v in kg_data.values())
        return has_anything, "generic non-empty check"

    if checker(kg_data):
        return True, f"relevant data found for {intent}"
    return False, f"no matching data in KG for {intent}"
