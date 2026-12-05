"""Sign-in expiry helpers. A session lasts until midnight America/Phoenix
of the day the user signed in, or until they sign out. No Streamlit import.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

PHOENIX_TZ_NAME = "America/Phoenix"
PHOENIX = ZoneInfo(PHOENIX_TZ_NAME)

# Pre-v2 Auth0 cookies stored x = issued_at + 30 days.
OLD_COOKIE_TTL_SECONDS = 30 * 86400


def end_of_sign_in_day(signed_in_at, tz=PHOENIX) -> float:
    """Unix timestamp of midnight at the end of the local calendar day.

    A sign-in at 10:00 or 23:59 on Dec 5 expires at 00:00 on Dec 6 (that tz).
    A sign-in exactly at midnight belongs to the new day and expires the
    following midnight.
    """
    dt = datetime.fromtimestamp(float(signed_in_at), tz)
    midnight = datetime(dt.year, dt.month, dt.day, tzinfo=tz) + timedelta(days=1)
    return midnight.timestamp()


def is_session_expired(now_ts, expires_at) -> bool:
    """True when now is at or after the expiry instant."""
    if expires_at is None or expires_at == "":
        return False
    try:
        return float(now_ts) >= float(expires_at)
    except (TypeError, ValueError):
        return False


def remaining_ms(now_ts, expires_at) -> int:
    """Milliseconds until expiry, or 0 if already expired or expiry is missing."""
    if expires_at is None or expires_at == "":
        return 0
    try:
        return max(0, int((float(expires_at) - float(now_ts)) * 1000))
    except (TypeError, ValueError):
        return 0


def cookie_expiry_ts(payload: dict, now_ts) -> float:
    """Honor a cookie's expiry, mapping older cookie formats to midnight.

    - No version (or v1): old 30-day cookie; x is issued + 30 days. Expire at
      midnight America/Phoenix of the inferred sign-in day (so today's
      production sign-ins last until tonight, not 30 days).
    - v2: short idle cookie from the unreleased branch. If it is still
      valid, keep the session until midnight of the current Phoenix day.
    - v3 or later: x is already the expiry timestamp (midnight of sign-in day).
    """
    try:
        x = float((payload or {}).get("x") or 0)
    except (TypeError, ValueError):
        return 0.0
    if x <= 0:
        return 0.0
    v = (payload or {}).get("v")
    try:
        now = float(now_ts)
    except (TypeError, ValueError):
        now = 0.0
    if v is None or v == "" or v == 1:
        issued = x - OLD_COOKIE_TTL_SECONDS
        return end_of_sign_in_day(issued)
    try:
        version = int(v)
    except (TypeError, ValueError):
        return 0.0
    if version == 2:
        if now < x:
            return end_of_sign_in_day(now)
        return x
    return x
