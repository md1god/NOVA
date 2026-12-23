"""Deterministic seeded mutation suites for NOVA's untrusted-input boundaries.

The earlier ad-hoc audits found host-language exceptions and acceptance disagreements;
these tests keep the same idea repeatable in CI. Each suite uses a fixed seed and a
fixed iteration count, and every mutation must either return a valid result or raise
NovaError. Any unexpected host exception is a bug and fails with the mutation record.
"""
import copy
import json
import random
import unittest
from pathlib import Path

from nova.core import NovaError, load_module, validate_module
from nova.obs import read_archive
from nova.receipt import make_receipt, verify_receipt
from nova.text import parse_text

ROOT = Path(__file__).resolve().parent.parent

PARSER_SEEDS = (
    (ROOT / "examples" / "add.nova").read_text(encoding="utf-8"),
    (ROOT / "examples" / "inputs.nova").read_text(encoding="utf-8"),
    """module f64_mix
graph main {
  input x: f64
  input y: f64
  s: f64 = core.f64.add(left: x, right: y)
  q: f64 = core.f64.div(left: s, right: y)
  ok: bool = core.f64.gt(left: q, right: x)
  out r = q
}
""",
    """module repeated
graph main {
  repeat i in 0..2 {
    n{i}: i32 = const {i}
  }
  out r = n1
}
""",
)
PARSER_TOKENS = (
    "\n", " ", "{", "}", "(", ")", "[", "]", ":", "=", "#", ",", ".",
    "input", "out", "repeat", "const", "core.f64.sqrt", "i32", "f64[]",
    "true", "false", "9" * 120, "é", "\\", "\t", "\x00",
)


def _mutate_text(rng, text):
    if len(text) > 4096:
        # Keep high-expansion seeds small before mutating them.
        text = text[:2048]
    choice = rng.randrange(6)
    if choice == 0 and text:
        return text[:rng.randrange(len(text) + 1)]
    if choice == 1:
        token = rng.choice(PARSER_TOKENS)
        at = rng.randrange(len(text) + 1)
        return text[:at] + token + text[at:]
    if choice == 2 and text:
        start = rng.randrange(len(text))
        end = min(len(text), start + rng.randrange(1, 12))
        return text[:start] + text[end:]
    if choice == 3:
        lines = text.splitlines(keepends=True)
        if lines:
            line = rng.choice(lines)
            lines.insert(rng.randrange(len(lines) + 1), line)
        return "".join(lines)
    if choice == 4 and text:
        chars = list(text)
        chars[rng.randrange(len(chars))] = rng.choice(PARSER_TOKENS)
        return "".join(chars)
    return text + "\n" + rng.choice(PARSER_TOKENS)


def _random_json_value(rng):
    return rng.choice((
        None, True, False, 0, 1, -1, 2**31, -(2**31) - 1, 2**63, 10**100,
        "", "x", "a.b", "core.f64.sqrt", [], [1, 2], {}, {"name": "main"},
        {"value": 1}, 1.5, float("nan"), float("inf"),
    ))


def _json_paths(value, prefix=()):
    paths = [prefix]
    if isinstance(value, dict):
        for key, child in value.items():
            paths.extend(_json_paths(child, prefix + (key,)))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            paths.extend(_json_paths(child, prefix + (index,)))
    return paths


def _mutate_json(rng, value):
    target = copy.deepcopy(value)
    paths = _json_paths(target)
    path = rng.choice(paths)
    if not path:
        return _random_json_value(rng)
    parent = target
    for step in path[:-1]:
        parent = parent[step]
    key = path[-1]
    action = rng.randrange(4)
    if action == 0 and isinstance(parent, dict):
        del parent[key]
    elif action == 1 and isinstance(parent, list):
        parent.pop(key)
    else:
        parent[key] = _random_json_value(rng)
    return target


def _mutate_bytes(rng, data):
    if not data:
        return b"x"
    choice = rng.randrange(5)
    if choice == 0:
        cut = rng.randrange(len(data) + 1)
        return data[:cut]
    if choice == 1:
        index = rng.randrange(len(data))
        return data[:index] + bytes([rng.randrange(256)]) + data[index + 1:]
    if choice == 2:
        start = rng.randrange(len(data))
        end = min(len(data), start + rng.randrange(1, 16))
        return data[:start] + data[end:]
    if choice == 3:
        token = rng.choice((b"{}", b"[]", b'":', b",", b"e999", b"NaN", b"__proto__", b"\xff", b"9" * 60))
        at = rng.randrange(len(data) + 1)
        return data[:at] + token + data[at:]
    index = rng.randrange(len(data))
    return data[:index] + b"\\" + data[index:]


class ParserMutationSuite(unittest.TestCase):
    def test_seeded_text_mutations_only_succeed_or_raise_nova_error(self):
        rng = random.Random(0x4E4F5641)  # "NOVA"
        for index in range(350):
            seed = rng.choice(PARSER_SEEDS)
            mutated = _mutate_text(rng, seed)
            with self.subTest(index=index, mutated=repr(mutated[:120])):
                try:
                    module = parse_text(mutated)
                except NovaError:
                    continue
                # A syntactically accepted module may still be rejected; it must not crash.
                try:
                    validate_module(module)
                except NovaError:
                    pass


class ModuleLoadMutationSuite(unittest.TestCase):
    def test_seeded_json_text_mutations_only_succeed_or_raise_nova_error(self):
        rng = random.Random(0x4C4F4144)  # "LOAD"
        seeds = [
            json.dumps(load_module(ROOT / "examples" / "add.json")),
            json.dumps(load_module(ROOT / "examples" / "add.json"), indent=2),
            json.dumps(parse_text(PARSER_SEEDS[2])),
        ]
        for index in range(250):
            mutated = _mutate_text(rng, rng.choice(seeds))
            with self.subTest(index=index, mutated=repr(mutated[:160])):
                try:
                    module = load_module(mutated)
                except NovaError:
                    continue
                self.assertIsInstance(module, dict)
                try:
                    validate_module(module)
                except NovaError:
                    pass


class ValidatorMutationSuite(unittest.TestCase):
    def test_seeded_json_mutations_only_succeed_or_raise_nova_error(self):
        rng = random.Random(0x56414C49)  # "VALI"
        seeds = [
            load_module(ROOT / "examples" / "add.json"),
            parse_text(PARSER_SEEDS[2]),
            parse_text((ROOT / "examples" / "collatz_claim.nova").read_text(encoding="utf-8")),
        ]
        for index in range(220):
            seed = copy.deepcopy(rng.choice(seeds))
            mutated = _mutate_json(rng, seed)
            with self.subTest(index=index, mutated=repr(str(mutated)[:160])):
                try:
                    validate_module(mutated)
                except NovaError:
                    pass


class ReceiptMutationSuite(unittest.TestCase):
    def test_seeded_receipt_mutations_return_problem_lists(self):
        rng = random.Random(0x52454350)  # "RECP"
        source = parse_text(PARSER_SEEDS[2])
        seed_receipt = make_receipt(source, inputs={"x": 4.0, "y": 2.0})
        self.assertEqual(verify_receipt(copy.deepcopy(seed_receipt)), [])
        for index in range(180):
            mutated = _mutate_json(rng, seed_receipt)
            with self.subTest(index=index, mutated=repr(str(mutated)[:160])):
                problems = verify_receipt(mutated)
                self.assertIsInstance(problems, list)
                self.assertTrue(all(isinstance(item, str) for item in problems))


class ArchiveMutationSuite(unittest.TestCase):
    def test_seeded_archive_mutations_only_return_or_raise_nova_error(self):
        rng = random.Random(0x4F425341)  # "OBSA"
        fixture = (ROOT / "tests" / "fixtures" / "explorer-archive.json").read_bytes()
        self.assertIsInstance(read_archive(fixture), dict)
        for index in range(250):
            mutated = _mutate_bytes(rng, fixture)
            with self.subTest(index=index, mutated=repr(mutated[:120])):
                try:
                    result = read_archive(mutated)
                except NovaError:
                    continue
                self.assertIsInstance(result, dict)
                json.dumps(result)


if __name__ == "__main__":
    unittest.main()
