"""
Qwen-based Intent Validation
Validates mBERT intent classification using Qwen LLM
"""

from typing import Tuple
import re
from app.utils.logger import get_logger

logger = get_logger(__name__)

# All 10 valid intents (including OUT_OF_SCOPE)
VALID_INTENTS = [
    "SUITABILITY",
    "CONTRASTIVE", 
    "COUNTERFACTUAL",
    "DIAGNOSIS",
    "TREATMENT",
    "RISK_ASSESSMENT",
    "YIELD_QUERY",
    "SCHEME_LOOKUP",
    "WHAT_IF",
    "CROP_CONFLICT",
    "OUT_OF_SCOPE"
]


def validate_intent_with_qwen(query: str, mbert_intent: str, mbert_confidence: float) -> Tuple[str, str]:
    """
    Validate mBERT intent classification using Qwen.
    
    Args:
        query: User's query
        mbert_intent: Intent predicted by mBERT
        mbert_confidence: Confidence score from mBERT
    
    Returns:
        (final_intent, reason)
        - final_intent: Validated intent (one of 10 valid intents)
        - reason: "mbert_confirmed" or "qwen_corrected"
    """
    try:
        from app.services.qwen_service_api import get_qwen_service
        qwen = get_qwen_service()
        
        # Build validation prompt
        prompt = f"""You are an intent validation expert for an agricultural AI system.

The system classified this query with intent: {mbert_intent}

Query: "{query}"

Your task: Verify if the intent classification is correct.

Valid intents (choose ONLY from these 10):
1. SUITABILITY - Finding best crops for soil/location/conditions
2. CONTRASTIVE - Comparing two or more crops
3. COUNTERFACTUAL - What-if scenarios about growing conditions
4. DIAGNOSIS - Identifying diseases/pests affecting crops
5. TREATMENT - Finding treatments for diseases/pests
6. RISK_ASSESSMENT - Assessing disease/pest risks for crops
7. YIELD_QUERY - Questions about crop yield/production
8. SCHEME_LOOKUP - Government schemes/subsidies for farmers
9. WHAT_IF - Hypothetical farming scenarios
10. CROP_CONFLICT - Crop rotation conflicts
11. OUT_OF_SCOPE - Non-agricultural queries (moon, mars, space, ocean, etc.)

CRITICAL RULES:
- If the query is about moon, mars, space, ocean, underwater, antarctica, or any non-Earth/non-agricultural environment → OUT_OF_SCOPE
- If the query is about agriculture in India/Tamil Nadu → choose appropriate agricultural intent
- You MUST respond with ONLY the intent name (e.g., "SUITABILITY" or "OUT_OF_SCOPE")
- Do NOT add explanations, just the intent name

Your answer (one word only):"""

        response = qwen._generate(prompt, max_tokens=20).strip().upper()
        
        # Extract intent from response
        qwen_intent = None
        for intent in VALID_INTENTS:
            if intent in response:
                qwen_intent = intent
                break
        
        if not qwen_intent:
            logger.warning(f"Qwen returned invalid intent: {response}, keeping mBERT intent")
            return mbert_intent, "mbert_fallback"
        
        # Check if Qwen agrees with mBERT
        if qwen_intent == mbert_intent:
            logger.info(f"Qwen confirmed mBERT intent: {mbert_intent}")
            return mbert_intent, "mbert_confirmed"
        else:
            logger.info(f"Qwen corrected intent: {mbert_intent} → {qwen_intent}")
            return qwen_intent, "qwen_corrected"
            
    except Exception as e:
        logger.error(f"Qwen validation failed: {str(e)}, using mBERT intent")
        return mbert_intent, "validation_failed"


def should_reject_query(intent: str) -> bool:
    """Check if query should be rejected immediately."""
    return intent == "OUT_OF_SCOPE"
