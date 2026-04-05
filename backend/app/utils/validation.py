"""
Input validation and sanitization for user queries.
"""
import re
from typing import Optional, Tuple


def sanitize_query(text: str, max_length: int = 1000) -> Optional[str]:
    """
    Sanitize user query: trim, length check, basic XSS prevention.
    Returns None if invalid.
    """
    if not text or not isinstance(text, str):
        return None
    # Trim whitespace
    cleaned = text.strip()
    # Length check
    if len(cleaned) > max_length:
        return None
    if len(cleaned) < 1:
        return None
    # Remove potential script tags (basic XSS prevention)
    cleaned = re.sub(r"<script[^>]*>.*?</script>", "", cleaned, flags=re.IGNORECASE | re.DOTALL)
    # Remove null bytes
    cleaned = cleaned.replace("\x00", "")
    return cleaned if cleaned else None


def validate_query(text: str) -> Tuple[bool, Optional[str]]:
    """
    Validate query input.
    Returns (is_valid, error_message).
    """
    if not text:
        return False, "Query text is required"
    if not isinstance(text, str):
        return False, "Query must be a string"
    sanitized = sanitize_query(text)
    if sanitized is None:
        return False, f"Query must be between 1 and 1000 characters"
    return True, None
