from typing import Any

from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response


class DomainError(Exception):
    """Base exception for application domain errors."""

    status_code: int = status.HTTP_400_BAD_REQUEST

    def __init__(self, message: str = "A domain error occurred") -> None:
        super().__init__(message)
        self.message = message


class EntityNotFoundError(DomainError):
    """Raised when a requested domain entity cannot be found by its identifier."""

    status_code = status.HTTP_404_NOT_FOUND

    def __init__(self, message: str = "Resource Not Found") -> None:
        super().__init__(message)


class ConflictError(DomainError):
    """Raised when a uniqueness or state conflict occurs (e.g., duplicate email)."""

    status_code = status.HTTP_409_CONFLICT

    def __init__(self, message: str = "Conflict occurred") -> None:
        super().__init__(message)


class DomainValidationError(DomainError):
    """Raised when a domain business rule or input invariant is violated."""

    status_code = status.HTTP_400_BAD_REQUEST

    def __init__(self, message: str = "Validation error") -> None:
        super().__init__(message)


class AuthenticationError(DomainError):
    """Raised when user login credentials are invalid."""

    status_code = status.HTTP_401_UNAUTHORIZED

    def __init__(self, message: str = "Invalid credentials") -> None:
        super().__init__(message)


class UnauthorizedError(DomainError):
    """Raised when authentication credentials or JWT tokens are missing or invalid."""

    status_code = status.HTTP_401_UNAUTHORIZED

    def __init__(
        self,
        message: str = "Unauthorized / Missing or Invalid JWT Token",
    ) -> None:
        super().__init__(message)


def _extract_first_error(detail: Any, prefix: str = "") -> str:
    # Recursively flatten nested DRF error dicts/lists into one readable message
    # (e.g. `body.email: Enter a valid email address.`).
    if isinstance(detail, dict):
        for key, value in detail.items():
            field_path = f"{prefix}.{key}" if prefix else str(key)
            return _extract_first_error(value, field_path)
        return "Validation error"
    if isinstance(detail, list):
        if not detail:
            return "Validation error"
        first = detail[0]
        if isinstance(first, (dict, list)):
            return _extract_first_error(first, prefix)
        return f"{prefix}: {first}" if prefix else str(first)
    return f"{prefix}: {detail}" if prefix else str(detail)


def format_serializer_error(errors: Any, prefix: str = "body") -> str:
    """Format DRF serializer errors into a single human-readable message."""
    return _extract_first_error(errors, prefix)


def custom_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Final error stage in the DRF request pipeline.

    Every DomainError or DRF APIException raised during authentication,
    validation, or view execution is normalized into `{"error": "<message>"}`.
    Returning None lets Django handle unexpected 500 errors normally.
    """
    # Step 1: Handle our domain exceptions directly using their declared HTTP status.
    if isinstance(exc, DomainError):
        return Response({"error": exc.message}, status=exc.status_code)

    # Step 2: Delegate built-in DRF exceptions (e.g. malformed JSON, method not allowed)
    # to DRF's default handler, then reshape the response body into {"error": ...}.
    # Imported lazily to avoid a circular import when DRF loads DEFAULT_AUTHENTICATION_CLASSES.
    from rest_framework.views import exception_handler

    response = exception_handler(exc, context)
    if response is not None:
        if isinstance(exc, ValidationError):
            detail = _extract_first_error(exc.detail)
        elif isinstance(exc, APIException):
            raw = exc.detail
            detail = str(raw) if not isinstance(raw, (dict, list)) else _extract_first_error(raw)
        else:
            detail = "An HTTP error occurred"
        return Response({"error": detail}, status=response.status_code)

    return None
