import unittest

from nova import NovaError
from nova.core import validate_module


def module():
    node = {"id": "a", "op": "core.const", "version": 1, "inputs": {},
            "outputs": {"value": "i32"}, "attributes": {"value": 1}}
    return {"format": "nova.graph/0.1",
            "graphs": [{"name": "main", "nodes": [node], "outputs": {"r": "a.value"}}]}


class StrictSchema(unittest.TestCase):
    """The Python validator must be at least as strict as the browser verifier."""

    def test_valid_module(self):
        validate_module(module())

    def test_boolean_version_rejected(self):
        bad = module()
        bad["graphs"][0]["nodes"][0]["version"] = True
        with self.assertRaises(NovaError):
            validate_module(bad)

    def test_unknown_fields_rejected(self):
        for target in (lambda m: m, lambda m: m["graphs"][0], lambda m: m["graphs"][0]["nodes"][0]):
            bad = module()
            target(bad)["ensure"] = ["a"]
            with self.assertRaises(NovaError):
                validate_module(bad)
