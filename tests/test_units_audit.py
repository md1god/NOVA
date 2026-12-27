"""Regression tests for external audit findings on the units library and capabilities."""
import contextlib
import copy
import io
import math
import sys
import unittest
from pathlib import Path
from unittest import mock

from nova import cli

from nova.core import Capability, release_capabilities
from nova.errors import NovaError
from nova.units import Dimension, Measurement, Quantity, Unit, cm, m, s

LENGTH = Dimension({"length": 1})


def unit(scale, name="u"):
    return Unit(name, LENGTH, scale)


class Conversion(unittest.TestCase):
    def test_intermediate_overflow_and_underflow_do_not_change_the_result(self):
        for scale in (1e308, 1e-308):
            same = unit(scale)
            self.assertEqual(same.convert(2.0, same), 2.0)
            self.assertEqual(Measurement(2.0, 1.0, same).to(same).value, 2.0)
        self.assertEqual(Measurement(1e308, 0.0, unit(1e-308)).to(unit(1e308)).value, 1e-308)

    def test_unrepresentable_results_fail_closed(self):
        for value, source, target in ((1e300, 1e300, 1.0), (1e-300, 1e-300, 1.0)):
            with self.assertRaises(NovaError):
                unit(source).convert(value, unit(target))
        with self.assertRaises(NovaError):
            Quantity(10 ** 400, m)

    def test_equality_is_neither_blind_to_overflow_nor_to_rounding(self):
        huge = unit(1e308)
        self.assertNotEqual(Quantity(2, huge), Quantity(3, huge))
        self.assertEqual(Quantity(3, unit(0.1)), Quantity(0.3, m))
        self.assertNotEqual(Quantity(1, m), Quantity(1.000001, m))


class Uncertainty(unittest.TestCase):
    def test_tiny_and_huge_uncertainties_survive(self):
        tiny = Measurement(1.0, 1e-200, m)
        self.assertEqual((tiny + tiny).uncertainty, math.hypot(1e-200, 1e-200))
        self.assertGreater((tiny * tiny).uncertainty, 0.0)
        small = Measurement(1e-170, 1e-180, s)
        self.assertAlmostEqual((Measurement(1.0, 0.0, m) / small).relative_uncertainty, 1e-10)
        big = Measurement(1.0, 1e200, m)
        self.assertEqual((big - big).uncertainty, math.hypot(1e200, 1e200))

    def test_lost_or_infinite_uncertainty_is_refused(self):
        tiny = Measurement(1e-200, 1e-200, m)
        with self.assertRaises(NovaError):
            tiny * tiny
        with self.assertRaises(NovaError):
            Measurement(5e-324, 1e300, m).relative_uncertainty


class Values(unittest.TestCase):
    def test_dimension_exponents_are_checked(self):
        for bad in ({"length": True}, ["length"], "length", 3):
            with self.assertRaises(NovaError):
                Dimension(bad)
        with self.assertRaises(TypeError):
            LENGTH ** True

    def test_values_cannot_be_changed_after_creation(self):
        for item, name in ((Dimension({"time": 1}), "_exponents"), (Quantity(1, m), "value"),
                           (Measurement(1, 0, cm), "uncertainty")):
            with self.assertRaises(AttributeError):
                setattr(item, name, 5)
        self.assertEqual(copy.deepcopy(Measurement(1, 0.5, cm)).uncertainty, 0.5)
        self.assertEqual(copy.copy(LENGTH), LENGTH)

    def test_seventh_dimension_is_luminous_intensity(self):
        from nova.units import cd
        self.assertEqual(cd.dimension.exponents, {"luminous_intensity": 1})
        self.assertEqual(Dimension({"luminosity": 1}), cd.dimension)


class Cleanup(unittest.TestCase):
    def test_a_closed_capability_grants_nothing(self):
        capability = Capability("trace", closed=True)
        self.assertTrue(capability.revoked)

    def test_a_failed_release_can_be_retried(self):
        calls = []

        class Flaky:
            def close(self):
                calls.append(1)
                if len(calls) == 1:
                    raise OSError("busy")

        capability = Capability("file", Flaky())
        with self.assertRaises(OSError):
            release_capabilities({"file": capability})
        self.assertTrue(capability.revoked, "a failed release must still refuse new effects")
        self.assertFalse(capability.closed)
        release_capabilities({"file": capability})
        release_capabilities({"file": capability})
        self.assertTrue(capability.closed)
        self.assertEqual(len(calls), 2)


class CliCleanup(unittest.TestCase):
    def test_the_cli_releases_its_grants_on_success_and_on_error(self):
        module = str(Path(__file__).resolve().parent.parent / "examples" / "add.json")
        for argv, code in ((["nova", module], 0), (["nova", module, "--graph", "missing"], 2)):
            with mock.patch.object(sys, "argv", argv), mock.patch.object(cli, "release_capabilities") as released, \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main(), code)
            released.assert_called_once()


if __name__ == "__main__":
    unittest.main()
