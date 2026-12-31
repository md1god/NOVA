#!/usr/bin/env python3
"""CLI for the NOVA agent benchmark reducer (U14-7).

Usage:
    python3 benchmarks/agent-benchmarks/run_benchmark.py \
        --manifest manifest.json --trials trials.json [--out report.json]

Exit codes: 0 success, 2 invalid input or incomplete matrix, 1 unexpected I/O.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from agent_benchmarks import evaluate_benchmark  # noqa: E402
from nova.errors import NovaError  # noqa: E402


def _pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _reject_constant(text: str) -> None:
    raise ValueError(f"non-finite JSON number {text!r}")


def load_json(path: str) -> object:
    text = Path(path).read_text(encoding="utf-8")
    return json.loads(
        text,
        object_pairs_hook=_pairs,
        parse_constant=_reject_constant,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, help="benchmark manifest JSON file")
    parser.add_argument("--trials", required=True, help="JSON file containing a list of trials")
    parser.add_argument("--out", help="write report JSON here instead of stdout")
    args = parser.parse_args(argv)
    try:
        manifest = load_json(args.manifest)
        trials = load_json(args.trials)
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: invalid JSON input: {exc}", file=sys.stderr)
        return 2
    try:
        report = evaluate_benchmark(manifest, trials)
    except NovaError as exc:
        print(f"error: {exc.code}: {exc}", file=sys.stderr)
        details = exc.payload.get("violations") if isinstance(exc.payload, dict) else None
        if details:
            for violation in details:
                print(f"  - {violation}", file=sys.stderr)
        return 2
    text = json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
