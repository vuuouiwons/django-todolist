import math
from typing import Any

from rest_framework import serializers

from apps.common.constants import DEFAULT_LIMIT, DEFAULT_PAGE, MAX_LIMIT
from apps.common.exceptions import DomainValidationError


def calculate_pagination_metadata(
    page: int,
    limit: int,
    total_items: int,
) -> dict[str, Any]:
    """Compute pagination metadata matching fastapi-todolist contract."""
    total_pages = math.ceil(total_items / limit) if total_items > 0 else 0
    return {
        "page": page,
        "limit": limit,
        "totalItems": total_items,
        "totalPages": total_pages,
        "hasNext": page < total_pages,
        "hasPrev": page > 1,
    }


def parse_pagination_params(query_params: Any) -> tuple[int, int]:
    """Validate and return (page, limit) query parameters."""
    raw_page = query_params.get("page", DEFAULT_PAGE)
    raw_limit = query_params.get("limit", DEFAULT_LIMIT)

    try:
        page = int(raw_page)
    except (TypeError, ValueError) as exc:
        raise DomainValidationError("query.page: Input should be a valid integer") from exc
    if page < 1:
        raise DomainValidationError("query.page: Input should be greater than or equal to 1")

    try:
        limit = int(raw_limit)
    except (TypeError, ValueError) as exc:
        raise DomainValidationError("query.limit: Input should be a valid integer") from exc
    if limit < 1:
        raise DomainValidationError("query.limit: Input should be greater than or equal to 1")
    if limit > MAX_LIMIT:
        raise DomainValidationError(
            f"query.limit: Input should be less than or equal to {MAX_LIMIT}"
        )

    return page, limit


def parse_positive_int_id(raw_id: str | int) -> int:
    """Validate a path ID parameter is a positive integer (> 0), raising 400 otherwise."""
    try:
        parsed = int(raw_id)
    except (TypeError, ValueError) as exc:
        raise DomainValidationError("path.id: Input should be a valid integer") from exc
    if parsed <= 0:
        raise DomainValidationError("path.id: Input should be greater than 0")
    return parsed


class BulkDeleteRequestSerializer(serializers.Serializer):
    """Bulk deletion payload containing one or more resource identifiers."""

    ids = serializers.ListField(
        child=serializers.IntegerField(),
        allow_empty=False,
    )
