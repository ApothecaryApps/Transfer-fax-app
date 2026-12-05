"""Offline tests for store profiles and idle-timeout logic."""

import unittest

from idle_timeout import (
    DEFAULT_IDLE_TIMEOUT_MINUTES,
    idle_timeout_minutes,
    is_idle,
    remaining_idle_ms,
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


class IdleTimeoutMinutesTests(unittest.TestCase):
    def test_default_when_blank_or_invalid(self):
        self.assertEqual(idle_timeout_minutes(None), DEFAULT_IDLE_TIMEOUT_MINUTES)
        self.assertEqual(idle_timeout_minutes(""), 30)
        self.assertEqual(idle_timeout_minutes("nope"), 30)
        self.assertEqual(idle_timeout_minutes(0), 30)
        self.assertEqual(idle_timeout_minutes(-5), 30)

    def test_parses_int_and_numeric_string(self):
        self.assertEqual(idle_timeout_minutes(15), 15)
        self.assertEqual(idle_timeout_minutes(" 45 "), 45)
        self.assertEqual(idle_timeout_minutes("30.0"), 30)


class IsIdleTests(unittest.TestCase):
    def test_no_prior_activity_is_not_idle(self):
        self.assertFalse(is_idle(1_000_000, None, 30))

    def test_boundary_at_exactly_timeout(self):
        start = 1_000_000.0
        self.assertFalse(is_idle(start + 30 * 60 - 1, start, 30))
        self.assertTrue(is_idle(start + 30 * 60, start, 30))
        self.assertTrue(is_idle(start + 30 * 60 + 1, start, 30))

    def test_custom_window(self):
        start = 500.0
        self.assertFalse(is_idle(start + 59, start, 1))
        self.assertTrue(is_idle(start + 60, start, 1))

    def test_remaining_ms(self):
        start = 1_000.0
        self.assertEqual(remaining_idle_ms(start, start, 1), 60_000)
        self.assertEqual(remaining_idle_ms(start + 60, start, 1), 0)
        self.assertEqual(remaining_idle_ms(start, None, 1), 60_000)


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
