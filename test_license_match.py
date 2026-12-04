"""Offline tests for license auto-approve matching. No live Google Sheet writes."""

import unittest

from license_match import (
    AUTO_APPROVED_BY,
    find_license_match,
    license_link_updates,
    normalize_license_number,
)


def row(**kwargs):
    base = {
        "email": "",
        "full_name": "",
        "role": "",
        "license_state": "",
        "license_number": "",
        "pharmacy_name": "",
        "pharmacy_store_number": "",
        "pharmacy_city": "",
        "pharmacy_state": "",
        "vouched_by": "",
        "status": "pending",
        "phone": "",
    }
    base.update(kwargs)
    return base


class NormalizeTests(unittest.TestCase):
    def test_strips_spaces_dashes_and_case(self):
        self.assertEqual(normalize_license_number(" S-012 345 "), "s012345")
        self.assertEqual(normalize_license_number("s012345"), "s012345")
        self.assertEqual(normalize_license_number("S012345"), "s012345")

    def test_unicode_dashes_and_blank(self):
        self.assertEqual(normalize_license_number("S\u2013012345"), "s012345")
        self.assertEqual(normalize_license_number("  --  "), "")
        self.assertEqual(normalize_license_number(""), "")
        self.assertEqual(normalize_license_number(None), "")


class FindMatchTests(unittest.TestCase):
    def test_no_match_or_blank_license(self):
        rows = [row(email="a@x.com", license_number="S111", status="approved")]
        self.assertIsNone(find_license_match(rows, "S222"))
        self.assertIsNone(find_license_match(rows, "  "))
        self.assertIsNone(find_license_match([], "S111"))

    def test_matches_approved_ignoring_spaces_and_case(self):
        approved = row(email="craig@x.com", license_number="S-012345", status="approved")
        pending = row(phone="+15551212", license_number="s012345", status="pending")
        found = find_license_match(
            [approved, pending], "S 012345", skip_phone="+15551212"
        )
        self.assertIs(found, approved)

    def test_skips_own_row_by_email_and_phone(self):
        own = row(email="me@x.com", phone="+15551111111", license_number="S1", status="approved")
        self.assertIsNone(find_license_match([own], "S1", skip_email="me@x.com"))
        self.assertIsNone(find_license_match([own], "S1", skip_phone="555-111-1111"))

    def test_ignores_pending_source(self):
        other_pending = row(email="other@x.com", license_number="S1", status="pending")
        self.assertIsNone(find_license_match([other_pending], "S1", skip_email="me@x.com"))

    def test_denied_beats_approved(self):
        approved = row(email="ok@x.com", license_number="S1", status="approved")
        denied = row(email="no@x.com", license_number="S1", status="denied")
        found = find_license_match([approved, denied], "S1", skip_phone="+15550000000")
        self.assertIs(found, denied)
        # Order should not matter.
        found = find_license_match([denied, approved], "S1", skip_phone="+15550000000")
        self.assertIs(found, denied)

    def test_suspended_match(self):
        suspended = row(email="s@x.com", license_number="T99", status="suspended")
        found = find_license_match([suspended], "T99")
        self.assertIs(found, suspended)


class LinkUpdatesTests(unittest.TestCase):
    def test_approved_copies_blanks_only_and_sets_reason(self):
        new = row(
            phone="+19285551212",
            full_name="Pat Lee",
            role="Pharmacist",
            license_number="S012345",
            license_state="AZ",
            status="pending",
        )
        source = row(
            email="pat@x.com",
            full_name="Patricia Lee",
            role="Pharmacist",
            license_number="S012345",
            license_state="AZ",
            pharmacy_name="Payson Apothecary",
            pharmacy_store_number="1",
            pharmacy_city="Payson",
            pharmacy_state="AZ",
            vouched_by="Craig",
            status="approved",
        )
        new_u, src_u = license_link_updates(
            new, source, new_phone="+19285551212", approved_at="2026-12-04 10:00:00"
        )
        self.assertEqual(new_u["status"], "approved")
        self.assertEqual(new_u["approved_by"], AUTO_APPROVED_BY)
        self.assertEqual(new_u["approved_at"], "2026-12-04 10:00:00")
        # Blank cells are filled from the approved profile.
        self.assertEqual(new_u["email"], "pat@x.com")
        self.assertEqual(new_u["pharmacy_name"], "Payson Apothecary")
        self.assertEqual(new_u["pharmacy_store_number"], "1")
        self.assertEqual(new_u["pharmacy_city"], "Payson")
        self.assertEqual(new_u["pharmacy_state"], "AZ")
        self.assertEqual(new_u["vouched_by"], "Craig")
        # Already-filled name is left alone (form value wins).
        self.assertNotIn("full_name", new_u)
        self.assertNotIn("role", new_u)
        self.assertNotIn("license_number", new_u)
        # Approved row had no phone: write the new phone on it.
        self.assertEqual(src_u["phone"], "+19285551212")

    def test_does_not_overwrite_existing_source_phone(self):
        new = row(phone="+19285551212", license_number="S1", status="pending")
        source = row(email="a@x.com", license_number="S1", status="approved", phone="+16025550000")
        new_u, src_u = license_link_updates(new, source, new_phone="+19285551212")
        self.assertEqual(new_u["status"], "approved")
        self.assertEqual(src_u, {})

    def test_denied_sets_status_and_does_not_write_phone(self):
        new = row(phone="+19285551212", license_number="S1", status="pending")
        source = row(
            email="no@x.com",
            full_name="Blocked",
            license_number="S1",
            pharmacy_name="Old Shop",
            status="denied",
        )
        new_u, src_u = license_link_updates(new, source, new_phone="+19285551212")
        self.assertEqual(new_u["status"], "denied")
        self.assertEqual(new_u["approved_by"], "auto: license match (denied)")
        self.assertNotIn("approved_at", new_u)
        self.assertEqual(new_u["pharmacy_name"], "Old Shop")
        self.assertEqual(src_u, {})

    def test_no_phone_on_new_identity_skips_source_phone_write(self):
        new = row(email="new@x.com", license_number="S1", status="pending")
        source = row(email="old@x.com", license_number="S1", status="approved")
        new_u, src_u = license_link_updates(new, source, new_phone="")
        self.assertEqual(new_u["status"], "approved")
        self.assertEqual(src_u, {})


if __name__ == "__main__":
    unittest.main()
