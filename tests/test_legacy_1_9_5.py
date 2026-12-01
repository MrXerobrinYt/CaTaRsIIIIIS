import unittest

import legacy


class LegacyCompatibilityTests(unittest.TestCase):
    def test_add_error_adds_legacy_error(self):
        body = {"status": "error"}
        legacy.add_error(body, "report_reason", reason_max=120)
        self.assertEqual(body["error"], "Reason must be 1-120 characters long")

    def test_add_error_does_not_overwrite_existing_error(self):
        body = {"error": "existing"}
        legacy.add_error(body, "rate")
        self.assertEqual(body["error"], "existing")

    def test_unknown_key_is_ignored(self):
        body = {}
        legacy.add_error(body, "unknown")
        self.assertEqual(body, {})

    def test_legacy_obsolete_version(self):
        warnings = []
        legacy.warn_if_obsolete((1, 9, 6), warnings.append)
        self.assertEqual(len(warnings), 1)

    def test_legacy_supported_version_has_no_warning(self):
        warnings = []
        legacy.warn_if_obsolete((1, 9, 5), warnings.append)
        self.assertEqual(warnings, [])


if __name__ == "__main__":
    unittest.main()
