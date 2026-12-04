"""Match a pending user's AZ license to an existing Users-tab row.

Pure helpers only (no Sheet, no Streamlit) so they can be tested offline.
License numbers are compared after stripping spaces/dashes, case-insensitive.
Never log license numbers, names, phones, or emails from here.
"""

import re

# Copy these onto the new row only when that cell is still blank.
PROFILE_COPY_FIELDS = (
    "email",
    "full_name",
    "role",
    "license_state",
    "license_number",
    "pharmacy_name",
    "pharmacy_store_number",
    "pharmacy_city",
    "pharmacy_state",
    "vouched_by",
)

# Written to the approved_by column (already on the Users tab).
AUTO_APPROVED_BY = "auto: license match"

_BLOCKING_STATUSES = ("denied", "suspended")


def normalize_license_number(value: str) -> str:
    """Strip spaces and dashes, lowercase. Empty if nothing is left."""
    s = str(value or "").strip().lower()
    # Common dashes (hyphen, en-dash, em-dash) and regular / non-breaking spaces.
    for ch in (" ", "\u00a0", "-", "\u2013", "\u2014"):
        s = s.replace(ch, "")
    return s


def _phone_digits_key(phone: str) -> str:
    """Last 10 digits for US matching; empty if too short."""
    d = re.sub(r"\D", "", phone or "")
    if len(d) >= 10:
        return d[-10:]
    return d


def _is_same_identity(row: dict, skip_email: str, skip_phone_key: str) -> bool:
    """True if this row is the pending user we are submitting for."""
    row_email = str(row.get("email", "")).strip().lower()
    row_phone = _phone_digits_key(str(row.get("phone", "")))
    if skip_email and row_email and row_email == skip_email:
        return True
    if skip_phone_key and row_phone and row_phone == skip_phone_key:
        return True
    return False


def find_license_match(rows, license_number, skip_email="", skip_phone=""):
    """Return the best existing row whose license matches, or None.

    Skips the current user's own row (by email or phone).
    A denied or suspended match always wins — never auto-approve in that case.
    An approved match is used only when no blocked row has the same license.
    Pending rows are ignored (they are not a source of approval or denial).
    """
    target = normalize_license_number(license_number)
    if not target:
        return None
    skip_email = (skip_email or "").strip().lower()
    skip_phone_key = _phone_digits_key(skip_phone)
    blocked = None
    approved = None
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        if _is_same_identity(row, skip_email, skip_phone_key):
            continue
        if normalize_license_number(row.get("license_number", "")) != target:
            continue
        status = str(row.get("status", "")).strip().lower()
        if status in _BLOCKING_STATUSES and blocked is None:
            blocked = row
        elif status == "approved" and approved is None:
            approved = row
    return blocked if blocked is not None else approved


def _stored_phone(phone: str) -> str:
    """Prefer E.164 (+1…) when we have 10 US digits."""
    phone = (phone or "").strip()
    if not phone:
        return ""
    if phone.startswith("+"):
        return phone
    key = _phone_digits_key(phone)
    if len(key) == 10:
        return "+1" + key
    return phone


def license_link_updates(new_row, source_row, new_phone="", approved_at=""):
    """Build column updates to link a pending row to a matched profile.

    Returns (updates_for_new_row, updates_for_source_row) as dicts.
    Copies source profile fields into blank cells on the new row.
    If the source is approved and has no phone, and the new identity is a
    phone, write that phone onto the approved row (so later sign-ins match).
    Does not write a phone onto a denied or suspended row.
    """
    new_row = new_row or {}
    source_row = source_row or {}
    source_status = str(source_row.get("status", "")).strip().lower()
    if source_status not in ("approved",) + _BLOCKING_STATUSES:
        return {}, {}

    new_updates = {"status": source_status}
    if source_status == "approved":
        new_updates["approved_by"] = AUTO_APPROVED_BY
        if approved_at:
            new_updates["approved_at"] = approved_at
    else:
        new_updates["approved_by"] = f"{AUTO_APPROVED_BY} ({source_status})"

    for field in PROFILE_COPY_FIELDS:
        if str(new_row.get(field, "")).strip():
            continue
        src_val = str(source_row.get(field, "")).strip()
        if src_val:
            new_updates[field] = src_val

    source_updates = {}
    if source_status == "approved":
        phone_to_write = (new_phone or str(new_row.get("phone", ""))).strip()
        if phone_to_write and not str(source_row.get("phone", "")).strip():
            stored = _stored_phone(phone_to_write)
            if stored:
                source_updates["phone"] = stored

    return new_updates, source_updates
