"""Idle sign-out helpers. Pure logic — no Streamlit import."""

DEFAULT_IDLE_TIMEOUT_MINUTES = 30


def idle_timeout_minutes(raw, default: int = DEFAULT_IDLE_TIMEOUT_MINUTES) -> int:
    """Parse IDLE_TIMEOUT_MINUTES from a secret or env value. Invalid or
    non-positive values fall back to default (30)."""
    if raw is None or raw == "":
        return default
    try:
        minutes = int(float(str(raw).strip()))
    except (TypeError, ValueError):
        return default
    return minutes if minutes > 0 else default


def is_idle(now_ts, last_activity_ts, timeout_minutes) -> bool:
    """True when last activity is at least timeout_minutes ago.

    A missing last_activity_ts is not idle (first request of a fresh session).
    """
    if last_activity_ts is None:
        return False
    try:
        window = idle_timeout_minutes(timeout_minutes) * 60
    except Exception:
        window = DEFAULT_IDLE_TIMEOUT_MINUTES * 60
    try:
        return (float(now_ts) - float(last_activity_ts)) >= window
    except (TypeError, ValueError):
        return False


def remaining_idle_ms(now_ts, last_activity_ts, timeout_minutes) -> int:
    """Milliseconds until the idle limit, or 0 if already idle."""
    window = idle_timeout_minutes(timeout_minutes) * 60
    try:
        start = float(now_ts) if last_activity_ts is None else float(last_activity_ts)
        left = start + window - float(now_ts)
    except (TypeError, ValueError):
        left = window
    return max(0, int(left * 1000))
