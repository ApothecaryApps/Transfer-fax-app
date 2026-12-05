"""Requesting-pharmacy store profiles for the transfer form.

Edit this file to add or correct a store. Do not invent NPI or fax numbers.

Western Drug values match the previous on-form defaults exactly (including
phone 4321, which differs from the directory's 2916).

St. John's Drug address, phone, and fax come from the Pharmacy Fax Directory
row "ST JOHNS DRUG" (1155 W Cleveland, St. Johns, AZ 85936). NPI, DEA, and
staff names were not on that row, so those fields stay blank.
"""

DEFAULT_STORE_ID = "western-drug"

FORM_KEYS = (
    "req_name",
    "req_address",
    "req_citystatezip",
    "req_phone",
    "req_fax",
    "req_dea",
    "req_npi",
    "pharmacist_name",
    "tech_name",
)

_MISSING_LABELS = {
    "req_npi": "NPI",
    "req_dea": "DEA",
    "pharmacist_name": "supervising pharmacist",
    "tech_name": "technician",
}


def western_npi_value(secret_value: str = "") -> str:
    """Use WESTERN_NPI from secrets when set; otherwise the previous default."""
    return str(secret_value or "").strip() or "1285749200"


def _western(western_npi: str = "") -> dict:
    return {
        "id": DEFAULT_STORE_ID,
        "label": "Western Drug, Springerville AZ",
        "req_name": "Western Drug",
        "req_address": "106 East Main Street",
        "req_citystatezip": "Springerville, AZ 85938",
        "req_phone": "(928) 333-4321",
        "req_fax": "(928) 333-4328",
        "req_dea": "",
        "req_npi": western_npi_value(western_npi),
        "pharmacist_name": "Craig Mathews, PharmD",
        "tech_name": "Dantae Stires",
        "missing": (),
    }


def _st_johns() -> dict:
    # Directory row had no NPI, DEA, pharmacist, or technician — do not invent them.
    return {
        "id": "st-johns-drug",
        "label": "St. John's Drug, St. Johns AZ",
        "req_name": "St. John's Drug",
        "req_address": "1155 W Cleveland",
        "req_citystatezip": "St. Johns, AZ 85936",
        "req_phone": "(928) 337-2229",
        "req_fax": "(928) 337-1599",
        "req_dea": "",
        "req_npi": "",
        "pharmacist_name": "",
        "tech_name": "",
        "missing": ("req_npi", "pharmacist_name", "tech_name"),
    }


def stores_catalog(western_npi: str = "") -> list:
    """Return the built-in store profiles (Western first, then St. John's)."""
    return [_western(western_npi), _st_johns()]


def get_store(stores, store_id: str):
    """Return the profile with this id, or None."""
    want = (store_id or "").strip()
    for store in stores or []:
        if store.get("id") == want:
            return store
    return None


def form_values_for_store(store: dict) -> dict:
    """Map a profile to the form field keys (string values only)."""
    store = store or {}
    return {key: str(store.get(key, "") or "") for key in FORM_KEYS}


def store_missing_fields(store: dict) -> list:
    """Human-readable labels for profile fields that are still blank."""
    store = store or {}
    labels = []
    for key in store.get("missing") or ():
        if not str(store.get(key, "") or "").strip():
            labels.append(_MISSING_LABELS.get(key, key))
    return labels
