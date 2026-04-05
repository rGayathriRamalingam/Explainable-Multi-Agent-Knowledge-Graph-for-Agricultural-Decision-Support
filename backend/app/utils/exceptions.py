"""
Custom exceptions for better error handling.
"""


class AgriKGException(Exception):
    """Base exception for AGRI-KG-IR."""

    def __init__(self, message: str, status_code: int = 500):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class IntentClassificationError(AgriKGException):
    """Intent classification failed."""

    def __init__(self, message: str = "Intent classification failed"):
        super().__init__(message, status_code=500)


class EntityExtractionError(AgriKGException):
    """Entity extraction failed."""

    def __init__(self, message: str = "Entity extraction failed"):
        super().__init__(message, status_code=500)


class KGConnectionError(AgriKGException):
    """Knowledge Graph connection failed."""

    def __init__(self, message: str = "Knowledge Graph connection failed"):
        super().__init__(message, status_code=503)


class ExternalAPIError(AgriKGException):
    """External API call failed."""

    def __init__(self, message: str = "External API error", status_code: int = 503):
        super().__init__(message, status_code=status_code)


class ValidationError(AgriKGException):
    """Input validation failed."""

    def __init__(self, message: str = "Invalid input"):
        super().__init__(message, status_code=400)


class EntityLinkingError(AgriKGException):
    """Entity linking failed."""

    def __init__(self, message: str = "Entity linking failed"):
        super().__init__(message, status_code=500)
