import hashlib
import unittest

from nova.app_policy import AccessibilityReport, PermissionPolicy, UpdateManifest


class AppPolicyTests(unittest.TestCase):
    def test_permissions_are_explicit_and_revocable(self):
        policy = PermissionPolicy()
        self.assertFalse(policy.check("network"))
        with self.assertRaises(PermissionError):
            policy.require("network")
        policy.grant("network")
        policy.require("network")
        policy.revoke("network")
        with self.assertRaises(PermissionError):
            policy.require("network")

    def test_unknown_permission_is_rejected(self):
        with self.assertRaises(ValueError):
            PermissionPolicy({"shell"})
        with self.assertRaises(ValueError):
            PermissionPolicy().grant("unknown")

    def test_accessibility_thresholds_and_failure_details(self):
        passed = AccessibilityReport.from_audit(
            unlabeled_controls=[],
            contrast_ratios=[4.5, 7.0],
            keyboard_unreachable=[],
        )
        self.assertTrue(passed.ok())
        failed = AccessibilityReport.from_audit(
            unlabeled_controls=["save"],
            contrast_ratios=[4.49],
            keyboard_unreachable=["cancel"],
        )
        self.assertFalse(failed.ok())
        self.assertEqual(len(failed.issues), 3)

    def test_update_manifest_and_payload_integrity(self):
        payload = b"release payload"
        manifest = UpdateManifest(
            "nova-desktop", "1.2.3",
            "https://updates.example.invalid/nova/1.2.3",
            hashlib.sha256(payload).hexdigest(),
        )
        self.assertTrue(manifest.verify_payload(payload))
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            manifest.verify_payload(b"tampered")
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            UpdateManifest("app", "1.0.0", "http://updates.example/app", "0" * 64).validate()
        with self.assertRaisesRegex(ValueError, "semantic versioning"):
            UpdateManifest("app", "latest", "https://updates.example/app", "0" * 64).validate()


if __name__ == "__main__":
    unittest.main()
