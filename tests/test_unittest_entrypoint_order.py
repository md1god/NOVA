"""Prevent unittest entry points from hiding later test classes."""
import re
import unittest
from pathlib import Path

TEST_DIR = Path(__file__).resolve().parent


class UnittestEntrypointOrderTests(unittest.TestCase):
    def test_main_guard_follows_all_test_definitions(self):
        for path in sorted(TEST_DIR.glob("test_*.py")):
            if path.name == Path(__file__).name:
                continue
            source = path.read_text(encoding="utf-8")
            guard = source.find('if __name__ == "__main__":')
            if guard < 0:
                continue
            later_definition = re.search(
                r"(?m)^(?:class\\s+\\w+|def\\s+test_\\w+)", source[guard:]
            )
            with self.subTest(path=path.name):
                self.assertIsNone(
                    later_definition,
                    "unittest.main() executes before this test definition is loaded",
                )


if __name__ == "__main__":
    unittest.main()
