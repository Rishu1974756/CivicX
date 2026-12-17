import logging
import re
from typing import Any, Optional


_SENSITIVE_PARAM_PATTERN = re.compile(
    r"([?&](?:access_key|api_key|apiKey|apikey|signature|token|password)=)([^&\s]+)",
    re.IGNORECASE,
)
_MONGO_URI_PATTERN = re.compile(r"(mongodb(?:\+srv)?://[^:]+:)([^@]+)(@)", re.IGNORECASE)


def redact_secrets(text: str) -> str:
    """Mask sensitive query parameters and database passwords from strings before logging."""
    masked = _SENSITIVE_PARAM_PATTERN.sub(r"\1***REDACTED***", text)
    masked = _MONGO_URI_PATTERN.sub(r"\1***REDACTED***\3", masked)
    return masked


class SecretRedactionFilter(logging.Filter):
    """Logging filter that redacts credentials from formatted log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_secrets(record.msg)
        if record.args:
            record.args = tuple(
                redact_secrets(arg) if isinstance(arg, str) else arg for arg in record.args
            )
        return True


def configure_logging(level: int = logging.INFO) -> None:
    """Configure root logger with secret redaction."""
    root = logging.getLogger()
    if not root.handlers:
        logging.basicConfig(
            level=level,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        )
    else:
        root.setLevel(level)
    redaction_filter = SecretRedactionFilter()
    for handler in root.handlers:
        if not any(isinstance(f, SecretRedactionFilter) for f in handler.filters):
            handler.addFilter(redaction_filter)


class AppError(Exception):
    """Base application exception translated cleanly to safe JSON HTTP errors."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        error_code: str = "APP_ERROR",
        details: Optional[Any] = None,
    ) -> None:
        super().__init__(message)
        self.message = redact_secrets(message)
        self.status_code = status_code
        self.error_code = error_code
        self.details = details


class ValidationError(AppError):
    def __init__(self, message: str, details: Optional[Any] = None) -> None:
        super().__init__(message, status_code=422, error_code="VALIDATION_ERROR", details=details)


class AuthenticationError(AppError):
    def __init__(self, message: str = "Authentication failed.") -> None:
        super().__init__(message, status_code=401, error_code="AUTHENTICATION_ERROR")


class PermissionDeniedError(AppError):
    def __init__(self, message: str = "You do not have permission to access this resource.") -> None:
        super().__init__(message, status_code=403, error_code="PERMISSION_DENIED")


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found.") -> None:
        super().__init__(message, status_code=404, error_code="NOT_FOUND")


class ConflictError(AppError):
    def __init__(self, message: str = "Duplicate or conflicting request.") -> None:
        super().__init__(message, status_code=409, error_code="CONFLICT")


class ConfigurationError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=503, error_code="CONFIGURATION_ERROR")


class ExternalServiceError(AppError):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message, status_code=status_code, error_code="EXTERNAL_SERVICE_ERROR")
