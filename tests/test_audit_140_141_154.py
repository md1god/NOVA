"""Regression tests for audit findings 140, 141 and 154."""
import unittest

from nova import tensor
from nova.core import execute_module
from nova.errors import NovaError
from nova.text import parse_text


def run(line):
    return execute_module(parse_text("module m\ngraph g {\n " + line + "\n out r = label\n}\n"))["r"]


def descriptor(**extra):
    return {"format": tensor.TENSOR_FORMAT, "dtype": "f64", "shape": [1], "data": [1.0], **extra}


class HashInStrings(unittest.TestCase):
    def test_hash_inside_a_string_is_text(self):
        self.assertEqual(run('label: str = const "NOVA #1"'), "NOVA #1")

    def test_comment_after_a_string_is_still_removed(self):
        self.assertEqual(run('label: str = const "a \\" # b"  # trailing "comment'), 'a " # b')

    def test_unterminated_string_is_rejected(self):
        with self.assertRaises(NovaError):
            run('label: str = const "open # rest')


class TensorLimits(unittest.TestCase):
    def test_cell_limit_cannot_be_raised(self):
        with self.assertRaises(NovaError):
            tensor.validate_descriptor(descriptor(), max_cells=tensor.MAX_TENSOR_CELLS + 1)
        tensor.validate_descriptor(descriptor(), max_cells=1)

    def test_path_key_length(self):
        def with_key(length):
            return descriptor(source={"archiveFormat": tensor.ARCHIVE_FORMAT, "recordId": "a",
                                      "path": ["raw", "k" * length]})
        tensor.validate_descriptor(with_key(256))
        with self.assertRaises(NovaError):
            tensor.validate_descriptor(with_key(257))
