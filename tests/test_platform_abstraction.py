import copy
import unittest

from nova.errors import ErrorCategory, ErrorCode, NovaError
from nova.platform import (
    PLATFORM_DESCRIPTOR_FORMAT,
    build_platform_descriptor,
    declares_capability,
    validate_platform_descriptor,
)


class PlatformAbstractionTests(unittest.TestCase):
    def test_descriptor_is_deterministic_and_sorted(self):
        value = build_platform_descriptor(
            platform="linux",
            backend="gtk4-libadwaita",
            platform_version="GNOME-47",
            architecture="x86_64",
            capabilities=["input.keyboard", "accessibility.screen_reader", "window.resize"],
        )
        validated = validate_platform_descriptor(value)
        self.assertEqual(validated["format"], PLATFORM_DESCRIPTOR_FORMAT)
        self.assertEqual(
            validated["capabilities"],
            ["accessibility.screen_reader", "input.keyboard", "window.resize"],
        )
        self.assertEqual(value, build_platform_descriptor(
            platform="linux",
            backend="gtk4-libadwaita",
            platform_version="GNOME-47",
            architecture="x86_64",
            capabilities=["window.resize", "input.keyboard", "accessibility.screen_reader"],
        ))

    def test_platform_backend_pairings_are_explicit(self):
        invalid = (
            ("windows", "gtk4-libadwaita"),
            ("macos", "winui3"),
            ("linux", "appkit"),
            ("ios", "jetpack-compose"),
            ("android", "swiftui"),
            ("web", "gtk4-libadwaita"),
        )
        for platform, backend in invalid:
            with self.subTest(platform=platform, backend=backend), self.assertRaises(NovaError):
                build_platform_descriptor(
                    platform=platform,
                    backend=backend,
                    platform_version="1",
                    architecture="x86_64",
                    capabilities=[],
                )

    def test_unknown_platform_backend_and_capabilities_fail_closed(self):
        with self.assertRaises(NovaError) as caught:
            build_platform_descriptor(
                platform="unknown-os", backend="unknown-ui", platform_version="1",
                architecture="x86_64", capabilities=[],
            )
        self.assertEqual(caught.exception.code, ErrorCode.UNSUPPORTED_OPERATION)
        with self.assertRaises(NovaError):
            build_platform_descriptor(
                platform="linux", backend="gtk4-libadwaita", platform_version="1",
                architecture="x86_64", capabilities=["clipboard.elevated"],
            )
        with self.assertRaises(NovaError):
            build_platform_descriptor(
                platform="linux", backend="gtk4-libadwaita", platform_version="1",
                architecture="x86_64", capabilities=["input.keyboard", "input.keyboard"],
            )

    def test_descriptor_tampering_and_unknown_fields_are_rejected(self):
        value = build_platform_descriptor(
            platform="windows", backend="winui3", platform_version="Windows-11",
            architecture="x64", capabilities=["input.keyboard"],
        )
        tampered = copy.deepcopy(value)
        tampered["platform_version"] = "Windows-12"
        with self.assertRaises(NovaError):
            validate_platform_descriptor(tampered)
        extended = copy.deepcopy(value)
        extended["ambient_permissions"] = ["clipboard.read"]
        with self.assertRaises(NovaError):
            validate_platform_descriptor(extended)

    def test_declared_capabilities_are_descriptive_not_grants(self):
        value = build_platform_descriptor(
            platform="macos", backend="swiftui", platform_version="macOS-15",
            architecture="arm64", capabilities=["clipboard.read", "input.pointer"],
        )
        self.assertTrue(declares_capability(value, "clipboard.read"))
        self.assertFalse(declares_capability(value, "dialog.file_open"))
        self.assertNotIn("grants", value)
        self.assertNotIn("permissions", value)

    def test_bad_identifier_shapes_and_oversized_capability_lists_fail(self):
        for args in (
            {"platform_version": "../host"},
            {"architecture": "../arm64"},
        ):
            base = {
                "platform": "linux", "backend": "gtk4-libadwaita",
                "platform_version": "1", "architecture": "x86_64", "capabilities": [],
            }
            base.update(args)
            with self.subTest(args=args), self.assertRaises(NovaError):
                build_platform_descriptor(**base)
        with self.assertRaises(NovaError):
            build_platform_descriptor(
                platform="linux", backend="gtk4-libadwaita", platform_version="1",
                architecture="x86_64", capabilities=["input.keyboard"] * 65,
            )

    def test_descriptor_validation_rejects_unsorted_capabilities(self):
        value = build_platform_descriptor(
            platform="web", backend="dom", platform_version="1",
            architecture="wasm32", capabilities=["input.keyboard", "window.resize"],
        )
        value["capabilities"].reverse()
        with self.assertRaises(NovaError):
            validate_platform_descriptor(value)


if __name__ == "__main__":
    unittest.main()
