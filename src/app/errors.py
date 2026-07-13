"""Project-specific errors."""


class StuError(Exception):
    """Base project error."""


class ValidationError(StuError):
    """Raised when user or source data violates a domain rule."""


class SourceProvenanceError(StuError):
    """Raised when source-backed data lacks required provenance."""


class ProviderError(StuError):
    """Raised when an external provider returns a controlled failure."""

    def __init__(self, provider: str, status: str, message: str) -> None:
        super().__init__(message)
        self.provider = provider
        self.status = status
