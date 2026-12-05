"""Offline tests for store profiles and same-day (midnight) session expiry."""

import unittest
from datetime import datetime

from session_expiry import (
    OLD_COOKIE_TTL_SECONDS,
    PHOENIX,
    cookie_expiry_ts,
    end_of_sign_in_day,
    is_session_expired,
    remaining_ms,
)
from store_profiles import (
    DEFAULT_STORE_ID,
    FORM_KEYS,
    form_values_for_store,
    get_store,
    store_missing_fields,
    stores_catalog,
    western_npi_value,
)


def phoenix_ts(*parts) -> float:
    return datetime(*parts, tzinfo=PHOENIX).timestamp()


class EndOfSignInDayTests(unittest.TestCase):
    def test_midday_expires_at_next_midnight(self):
        signed = phoenix_ts(2026, 12, 5, 10, 0, 0)
        expires = end_of_sign_in_day(signed)
        self.assertEqual(
            datetime.fromtimestamp(expires, PHOENIX),
            datetime(2026, 12, 6, 0, 0, 0, tzinfo=PHOENIX),
        )
        self.assertFalse(is_session_expired(signed, expires))
        self.assertFalse(is_session_expired(expires - 1, expires))
        self.assertTrue(is_session_expired(expires, expires))
        self.assertTrue(is_session_expired(expires + 1, expires))

    def test_late_evening_still_expires_that_night(self):
        signed = phoenix_ts(2026, 12, 5, 23, 59, 59)
        expires = end_of_sign_in_day(signed)
        self.assertEqual(
            datetime.fromtimestamp(expires, PHOENIX),
            datetime(2026, 12, 6, 0, 0, 0, tzinfo=PHOENIX),
        )

    def test_exactly_midnight_belongs_to_the_new_day(self):
        signed = phoenix_ts(2026, 12, 6, 0, 0, 0)
        expires = end_of_sign_in_day(signed)
        self.assertEqual(
            datetime.fromtimestamp(expires, PHOENIX),
            datetime(2026, 12, 7, 0, 0, 0, tzinfo=PHOENIX),
        )

    def test_remaining_ms(self):
        expires = phoenix_ts(2026, 12, 6, 0, 0, 0)
        now = phoenix_ts(2026, 12, 5, 23, 59, 0)
        self.assertEqual(remaining_ms(now, expires), 60_000)
        self.assertEqual(remaining_ms(expires, expires), 0)
        self.assertEqual(remaining_ms(now, None), 0)


class CookieExpiryMappingTests(unittest.TestCase):
    def test_old_30_day_cookie_from_today_lasts_until_tonight(self):
        issued = phoenix_ts(2026, 12, 5, 9, 0, 0)
        payload = {"x": issued + OLD_COOKIE_TTL_SECONDS}
        now = phoenix_ts(2026, 12, 5, 15, 0, 0)
        expires = cookie_expiry_ts(payload, now)
        self.assertEqual(expires, end_of_sign_in_day(issued))
        self.assertFalse(is_session_expired(now, expires))
        self.assertTrue(is_session_expired(phoenix_ts(2026, 12, 6, 0, 0, 0), expires))

    def test_old_30_day_cookie_from_yesterday_is_already_expired(self):
        issued = phoenix_ts(2026, 12, 4, 16, 0, 0)
        payload = {"x": issued + OLD_COOKIE_TTL_SECONDS}
        now = phoenix_ts(2026, 12, 5, 10, 0, 0)
        expires = cookie_expiry_ts(payload, now)
        self.assertTrue(is_session_expired(now, expires))

    def test_v2_idle_cookie_still_valid_extends_to_tonight(self):
        now = phoenix_ts(2026, 12, 5, 10, 0, 0)
        payload = {"v": 2, "x": now + 30 * 60}
        expires = cookie_expiry_ts(payload, now)
        self.assertEqual(expires, end_of_sign_in_day(now))
        self.assertFalse(is_session_expired(now, expires))

    def test_v2_idle_cookie_already_expired_stays_expired(self):
        now = phoenix_ts(2026, 12, 5, 10, 0, 0)
        payload = {"v": 2, "x": now - 1}
        expires = cookie_expiry_ts(payload, now)
        self.assertTrue(is_session_expired(now, expires))

    def test_v3_uses_x_as_expiry(self):
        now = phoenix_ts(2026, 12, 5, 10, 0, 0)
        expires = end_of_sign_in_day(now)
        self.assertEqual(cookie_expiry_ts({"v": 3, "x": expires}, now), expires)
        self.assertFalse(is_session_expired(now, cookie_expiry_ts({"v": 3, "x": expires}, now)))


class StoreProfileTests(unittest.TestCase):
    def setUp(self):
        self.stores = stores_catalog()
        self.western = get_store(self.stores, "western-drug")
        self.st_johns = get_store(self.stores, "st-johns-drug")

    def test_catalog_order_and_default(self):
        self.assertEqual(DEFAULT_STORE_ID, "western-drug")
        self.assertEqual(self.stores[0]["id"], "western-drug")
        self.assertEqual(self.stores[1]["id"], "st-johns-drug")
        self.assertIsNone(get_store(self.stores, "missing"))
        self.assertIsNone(get_store([], "western-drug"))

    def test_western_keeps_previous_form_defaults(self):
        self.assertEqual(self.western["req_name"], "Western Drug")
        self.assertEqual(self.western["req_address"], "106 East Main Street")
        self.assertEqual(self.western["req_citystatezip"], "Springerville, AZ 85938")
        self.assertEqual(self.western["req_phone"], "(928) 333-4321")
        self.assertEqual(self.western["req_fax"], "(928) 333-4328")
        self.assertEqual(self.western["pharmacist_name"], "Craig Mathews, PharmD")
        self.assertEqual(self.western["tech_name"], "Dantae Stires")
        self.assertEqual(self.western["req_npi"], "1285749200")
        self.assertEqual(self.western["req_dea"], "")
        self.assertEqual(store_missing_fields(self.western), [])

    def test_western_npi_secret_override(self):
        self.assertEqual(western_npi_value(""), "1285749200")
        self.assertEqual(western_npi_value(" 1199000000 "), "1199000000")
        custom = get_store(stores_catalog(western_npi="1199000000"), "western-drug")
        self.assertEqual(custom["req_npi"], "1199000000")

    def test_st_johns_uses_directory_contact_but_no_invented_npi(self):
        self.assertEqual(self.st_johns["req_name"], "St. John's Drug")
        self.assertEqual(self.st_johns["req_address"], "1155 W Cleveland")
        self.assertEqual(self.st_johns["req_citystatezip"], "St. Johns, AZ 85936")
        self.assertEqual(self.st_johns["req_phone"], "(928) 337-2229")
        self.assertEqual(self.st_johns["req_fax"], "(928) 337-1599")
        self.assertEqual(self.st_johns["req_npi"], "")
        self.assertEqual(self.st_johns["req_dea"], "")
        self.assertEqual(self.st_johns["pharmacist_name"], "")
        self.assertEqual(self.st_johns["tech_name"], "")
        self.assertEqual(
            store_missing_fields(self.st_johns),
            ["NPI", "supervising pharmacist", "technician"],
        )

    def test_form_values_keys(self):
        values = form_values_for_store(self.western)
        self.assertEqual(set(values), set(FORM_KEYS))
        self.assertEqual(values["req_name"], "Western Drug")
        self.assertEqual(form_values_for_store(None)["req_name"], "")


if __name__ == "__main__":
    unittest.main()
