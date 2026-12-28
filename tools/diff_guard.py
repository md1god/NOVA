#!/usr/bin/env python3
"""Flag removed or weakened assertions/contracts/expected values in a diff.

Usage:
  git diff --unified=5 <range> | python3 tools/diff_guard.py
  python3 tools/diff_guard.py --range origin/main...HEAD

Exit codes:
  0  no hits
  1  hits found (review/justify each in PR)
  2  usage/input error
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass


ASSERT_RE = re.compile(
    r"\b(assert\w*|self\.assert\w+|require\w*|ensure\w*|must\b|should_not\b|pytest\.raises)\b"
)
# Strong assertion forms that can be weakened by replacement.
STRONG_ASSERT = {
    "assertEqual", "assertEquals", "assertNotEqual", "assertRaises", "assertRaisesRegex",
    "assertRegex", "assertNotRegex", "assertIn", "assertNotIn", "assertIs", "assertIsNot",
    "assertIsNone", "assertIsNotNone", "assertTrue", "assertFalse", "assertLess",
    "assertLessEqual", "assertGreater", "assertGreaterEqual", "assertCountEqual",
    "assertDictEqual", "assertListEqual", "assertSequenceEqual", "assertSetEqual",
    "assertMultiLineEqual", "assertAlmostEqual",
}
WEAK_ASSERT = {"assertTrue", "assertIsNotNone", "assertIsInstance"}
EXPECTED_VALUE_RE = re.compile(
    r"(\bassert\w*\b.*(==|!=|<=|>=|<|>)|\bassertEqual\b|\bassertRegex\b|"
    r"expected\b|golden\b|snapshot\b|\"status\"\s*:|\'status\'\s*:)"
)
CONTRACT_RE = re.compile(r"\b(requires?|ensures?|invariant|precondition|postcondition)\b", re.IGNORECASE)


@dataclass
class Hit:
    kind: str
    path: str
    line: str
    detail: str


def _is_test_or_contract_path(path: str) -> bool:
    p = path.lower()
    return (
        p.startswith("tests/")
        or "/tests/" in p
        or p.endswith("_test.py")
        or p.endswith(".test.js")
        or p.endswith(".test.mjs")
        or p.startswith("src/")
        or p.startswith("tools/")
        or p.startswith("web/")
    )


def _normalize_assert_name(line: str) -> str | None:
    m = re.search(r"\b(assert[A-Za-z_]+)\b", line)
    return m.group(1) if m else None


def parse_diff(text: str) -> list[Hit]:
    hits: list[Hit] = []
    path = ""
    hunk_removed: list[str] = []
    hunk_added: list[str] = []

    def flush_hunk() -> None:
        if not path or not _is_test_or_contract_path(path):
            hunk_removed.clear()
            hunk_added.clear()
            return
        removed_asserts = [l for l in hunk_removed if ASSERT_RE.search(l)]
        added_asserts = [l for l in hunk_added if ASSERT_RE.search(l)]
        removed_contracts = [l for l in hunk_removed if CONTRACT_RE.search(l)]
        removed_expected = [l for l in hunk_removed if EXPECTED_VALUE_RE.search(l)]

        # Removed assertions with no replacement assertions in same hunk.
        if removed_asserts and not added_asserts:
            for l in removed_asserts:
                hits.append(Hit("removed-assertion", path, l.strip(), "assertion removed with no assertion added in hunk"))
        elif removed_asserts and added_asserts:
            # Flag net reduction.
            if len(added_asserts) < len(removed_asserts):
                hits.append(Hit("weakened-assertion-count", path, removed_asserts[0].strip(),
                                f"assertions reduced in hunk ({len(removed_asserts)} removed, {len(added_asserts)} added)"))
            # Flag strong->weak replacements when obvious.
            removed_names = [_normalize_assert_name(l) for l in removed_asserts]
            added_names = [_normalize_assert_name(l) for l in added_asserts]
            for rn in removed_names:
                if rn and rn in STRONG_ASSERT and rn not in WEAK_ASSERT:
                    # if a weak assert appears but the strong one disappeared
                    if rn not in [a for a in added_names if a] and any(a in WEAK_ASSERT for a in added_names if a):
                        hits.append(Hit("weakened-assertion-kind", path, rn,
                                        f"strong assertion `{rn}` removed and weaker assertion added in same hunk"))

        # Removed contract markers (requires/ensures/etc.)
        for l in removed_contracts:
            if l not in hunk_added:
                hits.append(Hit("removed-contract", path, l.strip(), "contract/requires/ensures marker removed"))

        # Removed expected-value assertions/lines (when not already reported as removed-assertion)
        reported = {h.line for h in hits if h.path == path}
        for l in removed_expected:
            ls = l.strip()
            if ls in reported:
                continue
            if ASSERT_RE.search(l):
                continue  # already covered
            # only flag concrete expected-value lines
            if re.search(r"\bexpected\b|==\s*['\"\[{0-9]|['\"\[{0-9].*==", l):
                if ls not in {a.strip() for a in hunk_added}:
                    hits.append(Hit("removed-expected-value", path, ls, "expected-value line removed/changed"))

        hunk_removed.clear()
        hunk_added.clear()

    for raw in text.splitlines():
        if raw.startswith("diff --git "):
            flush_hunk()
            # diff --git a/x b/x
            m = re.search(r" b/(.+)$", raw)
            path = m.group(1) if m else ""
            continue
        if raw.startswith("@@"):
            flush_hunk()
            continue
        if raw.startswith("--- ") or raw.startswith("+++ ") or raw.startswith("index "):
            continue
        if raw.startswith("-") and not raw.startswith("---"):
            hunk_removed.append(raw[1:])
        elif raw.startswith("+") and not raw.startswith("+++"):
            hunk_added.append(raw[1:])
        else:
            # context line: don't flush (keep same hunk grouping by @@ only)
            pass
    flush_hunk()
    # dedupe identical hits
    seen = set()
    uniq = []
    for h in hits:
        k = (h.kind, h.path, h.line, h.detail)
        if k in seen:
            continue
        seen.add(k)
        uniq.append(h)
    return uniq


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Flag removed/weakened assertions, contracts, and expected values in a diff.")
    ap.add_argument("--range", help="git diff range, e.g. origin/main...HEAD")
    ap.add_argument("--staged", action="store_true", help="read staged diff")
    args = ap.parse_args(argv)

    if args.range:
        proc = subprocess.run(["git", "diff", "--unified=5", args.range], capture_output=True, text=True)
        if proc.returncode != 0:
            print(proc.stderr, file=sys.stderr)
            return 2
        diff_text = proc.stdout
    elif args.staged:
        proc = subprocess.run(["git", "diff", "--cached", "--unified=5"], capture_output=True, text=True)
        if proc.returncode != 0:
            print(proc.stderr, file=sys.stderr)
            return 2
        diff_text = proc.stdout
    else:
        diff_text = sys.stdin.read()

    hits = parse_diff(diff_text)
    if not hits:
        print("diff-guard: no removed/weakened assertions, contracts, or expected values detected")
        return 0

    print(f"diff-guard: {len(hits)} hit(s) ? justify each in PR")
    for h in hits:
        print(f"- [{h.kind}] {h.path}: {h.detail}")
        print(f"    {h.line}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
