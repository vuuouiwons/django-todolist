from datetime import datetime, timezone


def utc_now() -> datetime:
    """Return the current UTC timestamp."""
    return datetime.now(timezone.utc)


def format_iso_datetime(value: datetime | None) -> str:
    """Format a datetime into an ISO 8601 UTC string with milliseconds (e.g., 2026-11-18T03:00:00.000Z)."""
    resolved = value if value is not None else datetime.now(timezone.utc)
    if resolved.tzinfo is None:
        resolved = resolved.replace(tzinfo=timezone.utc)
    else:
        resolved = resolved.astimezone(timezone.utc)
    return resolved.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
