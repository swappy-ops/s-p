"""UTC helpers that preserve the project's naive-UTC ISO timestamp format."""

from datetime import datetime, timezone


def utcnow() -> datetime:
    """Return the current UTC instant as a naive value for legacy DB fields."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
