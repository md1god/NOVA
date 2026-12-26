#!/usr/bin/env python3
"""Deterministic NOVA conformance suite runner and reporter (S6-4).

Builds a deterministic manifest of conformance fixtures and runs them against
one backend or a backend matrix with clear pass/unsupported/fail counts.

This script layers reporting on top of ``nova.conformance``; it does not change
conformance semantics. "Unsupported" means a backend explicitly reported the
case outside its supported subset (NovaError.unsupported_by_backend).
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from nova.conformance import Skipped, load_cases, run_case  # noqa: E402
from nova.core import execute_module  # noqa: E402

SCHEMA = "nova.conformance-report/0.1"
MANIFEST_SCHEMA = "nova.conformance-manifest/0.1"
DEFAULT_BACKENDS = ("interpreter", "python", "wasm")


@dataclass(frozen=True)
class ManifestEntry:
    name: str
    kind: str
    path: str
    expected_keys: tuple[str, ...]
    expect_error: str | None = None

    def to_json(self) -> dict[str, Any]:
        data = asdict(self)
        data["expected_keys"] = list(self.expected_keys)
        return data


def _relpath(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def build_manifest(root: Path | str) -> dict[str, Any]:
    root = Path(root)
    cases = load_cases(root)
    if not cases:
        raise ValueError(f"No conformance fixtures found under {root}.")
    entries = []
    for case in cases:
        entries.append(
            ManifestEntry(
                name=case.name,
                kind=case.kind,
                path=_relpath(case.path, root),
                expected_keys=tuple(sorted(case.expected.keys())),
                expect_error=case.expected.get("error"),
            )
        )
    # load_cases already yields deterministic order (valid sorted, then invalid sorted).
    # Re-assert a stable sort key for manifest consumers.
    entries_sorted = sorted(entries, key=lambda e: (e.kind, e.name))
    return {
        "schema": MANIFEST_SCHEMA,
        "root": root.as_posix(),
        "case_count": len(entries_sorted),
        "kind_counts": {
            "valid": sum(1 for e in entries_sorted if e.kind == "valid"),
            "invalid": sum(1 for e in entries_sorted if e.kind == "invalid"),
        },
        "cases": [e.to_json() for e in entries_sorted],
    }


def _resolve_backend(name: str):
    name = name.strip().lower()
    if name in ("interpreter", "python-reference"):
        return "interpreter", execute_module, None
    if name == "python":
        from nova.pybackend import execute_module_compiled

        return "python", execute_module_compiled, None
    if name == "wasm":
        from nova import wasm

        if wasm.node_path() is None:
            return "wasm", None, "node is not installed (required for wasm backend)"
        return "wasm", wasm.execute_module_wasm, None
    raise ValueError(f"unknown backend: {name}")


def run_backend(root: Path | str, backend: str, *, verbose: bool = False) -> dict[str, Any]:
    root = Path(root)
    canonical_name, execute, unavailable = _resolve_backend(backend)
    report: dict[str, Any] = {
        "schema": SCHEMA,
        "root": root.as_posix(),
        "backend": canonical_name,
        "ok": False,
        "available": unavailable is None,
        "counts": {"total": 0, "passed": 0, "unsupported": 0, "failed": 0},
        "cases": [],
    }
    # Validate fixture files even when a backend is unavailable. Otherwise an
    # unavailable backend could hide an empty or malformed suite in a matrix.
    try:
        cases = load_cases(root)
    except (AssertionError, OSError, ValueError, RecursionError) as exc:
        report["fixture_error"] = f"Cannot load conformance fixtures ({type(exc).__name__}): {exc}"
        report["error"] = report["fixture_error"]
        report["failures"] = []
        return report
    report["counts"]["total"] = len(cases)
    if not cases:
        report["fixture_error"] = f"No conformance fixtures found under {root}."
        report["error"] = report["fixture_error"]
        report["failures"] = []
        return report
    if unavailable is not None:
        report["error"] = unavailable
        return report
    failures: list[dict[str, str]] = []
    for case in sorted(cases, key=lambda c: (c.kind, c.name)):
        entry = {"name": case.name, "kind": case.kind, "status": "passed"}
        try:
            run_case(case, execute)
        except Skipped as exc:
            entry["status"] = "unsupported"
            entry["message"] = str(exc)
            report["counts"]["unsupported"] += 1
        except AssertionError as exc:
            entry["status"] = "failed"
            entry["message"] = str(exc)
            report["counts"]["failed"] += 1
            failures.append({"name": case.name, "kind": case.kind, "message": str(exc)})
        except Exception as exc:  # noqa: BLE001 - report unexpected backend errors clearly
            entry["status"] = "failed"
            entry["message"] = f"unexpected {type(exc).__name__}: {exc}"
            report["counts"]["failed"] += 1
            failures.append({"name": case.name, "kind": case.kind, "message": entry["message"]})
        else:
            report["counts"]["passed"] += 1
        report["cases"].append(entry)
    report["ok"] = report["available"] and report["counts"]["failed"] == 0
    report["failures"] = failures
    return report


def run_matrix(root: Path | str, backends: list[str] | tuple[str, ...], *, verbose: bool = False) -> dict[str, Any]:
    root = Path(root)
    reports = [run_backend(root, b, verbose=verbose) for b in backends]
    total_failures = sum(r["counts"]["failed"] for r in reports)
    unavailable = [r["backend"] for r in reports if not r["available"]]
    fixture_errors = [r["backend"] for r in reports if r.get("fixture_error")]
    return {
        "schema": SCHEMA,
        "mode": "matrix",
        "root": root.as_posix(),
        "backends": [r["backend"] for r in reports],
        "ok": total_failures == 0 and not fixture_errors,
        "all_available": len(unavailable) == 0,
        "unavailable_backends": unavailable,
        "fixture_errors": fixture_errors,
        "summary": [
            {
                "backend": r["backend"],
                "available": r["available"],
                "total": r["counts"]["total"],
                "passed": r["counts"]["passed"],
                "unsupported": r["counts"]["unsupported"],
                "failed": r["counts"]["failed"],
                "ok": r["ok"],
                **({"error": r["error"]} if "error" in r else {}),
            }
            for r in reports
        ],
        "reports": reports,
    }


def compare_backends(root: Path | str, left: str, right: str) -> dict[str, Any]:
    """Case-by-case comparison of two backends on the same conformance corpus."""
    root = Path(root)
    left_report = run_backend(root, left)
    right_report = run_backend(root, right)
    # Index by (kind, name) for deterministic, case-level alignment.
    left_cases = {(c["kind"], c["name"]): c for c in left_report["cases"]}
    right_cases = {(c["kind"], c["name"]): c for c in right_report["cases"]}
    all_keys = sorted(set(left_cases) | set(right_cases))

    comparisons: list[dict[str, Any]] = []
    differences: list[dict[str, Any]] = []
    status_pairs: dict[str, int] = {}

    if left_report["available"] and right_report["available"]:
        for kind, name in all_keys:
            l = left_cases.get((kind, name))
            r = right_cases.get((kind, name))
            l_status = l["status"] if l else "missing"
            r_status = r["status"] if r else "missing"
            entry: dict[str, Any] = {
                "name": name,
                "kind": kind,
                "left": {"backend": left_report["backend"], "status": l_status},
                "right": {"backend": right_report["backend"], "status": r_status},
            }
            if l and "message" in l:
                entry["left"]["message"] = l["message"]
            if r and "message" in r:
                entry["right"]["message"] = r["message"]

            different = l_status != r_status
            # If both failed, surface message difference as informational but do not hide status equality.
            if not different and l_status == "failed":
                different = (l or {}).get("message") != (r or {}).get("message")
                if different:
                    entry["difference_kind"] = "failure_message"
            elif different:
                entry["difference_kind"] = "status"

            entry["different"] = different
            comparisons.append(entry)
            pair_key = f"{l_status}->{r_status}"
            status_pairs[pair_key] = status_pairs.get(pair_key, 0) + 1
            if different:
                differences.append(entry)

    available = left_report["available"] and right_report["available"]
    return {
        "schema": SCHEMA,
        "mode": "diff",
        "root": root.as_posix(),
        "left": left_report["backend"],
        "right": right_report["backend"],
        "ok": (
            available
            and left_report["counts"]["failed"] == 0
            and right_report["counts"]["failed"] == 0
            and not left_report.get("fixture_error")
            and not right_report.get("fixture_error")
        ),
        "available": available,
        "fixture_errors": [
            report["backend"] for report in (left_report, right_report) if report.get("fixture_error")
        ],
        "counts": {
            "total": len(comparisons),
            "same": len(comparisons) - len(differences),
            "different": len(differences),
            "left": left_report["counts"],
            "right": right_report["counts"],
        },
        "status_pairs": dict(sorted(status_pairs.items())),
        "differences": differences,
        "cases": comparisons,
        "reports": [left_report, right_report],
    }


def _format_counts(counts: dict[str, int]) -> str:
    return (
        f"total={counts['total']} passed={counts['passed']} "
        f"unsupported={counts['unsupported']} failed={counts['failed']}"
    )


def _print_run_report(report: dict[str, Any], *, verbose: bool = False) -> None:
    backend = report["backend"]
    if report.get("fixture_error"):
        print(f"backend={backend} invalid suite: {report['fixture_error']}")
        return
    if not report["available"]:
        print(f"backend={backend} unavailable: {report.get('error', 'unknown reason')}")
        return
    for case in report["cases"]:
        status = case["status"]
        if not verbose and status == "passed":
            continue
        label = {"passed": "ok  ", "unsupported": "skip", "failed": "FAIL"}.get(status, status)
        line = f"{label} {case['kind']}/{case['name']}"
        if "message" in case and status != "passed":
            line += f": {case['message']}"
        print(line)
    print(f"backend={backend} {_format_counts(report['counts'])}")
    if report["counts"]["unsupported"]:
        print(f"note: {report['counts']['unsupported']} unsupported case(s) were reported by the backend and are not counted as passes.")


def _print_matrix_report(report: dict[str, Any]) -> None:
    print(f"conformance matrix root={report['root']}")
    for row in report["summary"]:
        state = "ok" if row["ok"] else ("unavailable" if not row["available"] else "FAIL")
        line = (
            f"- {row['backend']}: {state} "
            f"(total={row['total']}, passed={row['passed']}, unsupported={row['unsupported']}, failed={row['failed']})"
        )
        if row.get("error"):
            line += f" [{row['error']}]"
        print(line)
    if report["unavailable_backends"]:
        print("unavailable backends: " + ", ".join(report["unavailable_backends"]))
    if report["ok"]:
        print("matrix: PASS")
    else:
        print("matrix: FAIL")


def _write_output(path: Path, content: str) -> bool:
    """Write a report and convert filesystem failures into a concise CLI error."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content.rstrip("\n") + "\n", encoding="utf-8")
    except OSError as exc:
        print(f"Cannot write report to {path}: {exc}", file=sys.stderr)
        return False
    return True


def _emit_json(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="NOVA conformance manifest/report/matrix (deterministic).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_manifest = sub.add_parser("manifest", help="Emit deterministic conformance fixture manifest (JSON).")
    p_manifest.add_argument("--root", default="conformance", help="Fixture root (default: conformance)")
    p_manifest.add_argument("--output", type=Path, help="Optional path to write manifest JSON")

    p_run = sub.add_parser("run", help="Run conformance fixtures against one backend.")
    p_run.add_argument("--root", default="conformance", help="Fixture root (default: conformance)")
    p_run.add_argument("--backend", choices=DEFAULT_BACKENDS, default="interpreter")
    p_run.add_argument("--json", action="store_true", help="Emit machine-readable JSON report")
    p_run.add_argument("-v", "--verbose", action="store_true", help="Include passing cases in output")
    p_run.add_argument("--output", type=Path, help="Optional path to write JSON report")

    p_matrix = sub.add_parser("matrix", help="Run conformance fixtures across a backend matrix.")
    p_matrix.add_argument("--root", default="conformance", help="Fixture root (default: conformance)")
    p_matrix.add_argument(
        "--backends",
        default=",".join(DEFAULT_BACKENDS),
        help="Comma-separated backends (default: interpreter,python,wasm)",
    )
    p_matrix.add_argument("--json", action="store_true", help="Emit machine-readable JSON report")
    p_matrix.add_argument("-v", "--verbose", action="store_true", help="Include passing cases in per-backend reports")
    p_matrix.add_argument("--output", type=Path, help="Optional path to write JSON report")
    p_matrix.add_argument(
        "--require-all",
        action="store_true",
        help="Fail if any selected backend is unavailable (default: fail only on case failures)",
    )

    p_diff = sub.add_parser("diff", help="Case-by-case comparison of two backends (machine-readable JSON).")
    p_diff.add_argument("--root", default="conformance", help="Fixture root (default: conformance)")
    p_diff.add_argument("--left", choices=DEFAULT_BACKENDS, default="interpreter", help="Left/backend A")
    p_diff.add_argument("--right", choices=DEFAULT_BACKENDS, default="python", help="Right/backend B")
    p_diff.add_argument("--json", action="store_true", help="Emit machine-readable JSON report (default output is JSON)")
    p_diff.add_argument("--output", type=Path, help="Optional path to write JSON report")
    p_diff.add_argument(
        "--fail-on-diff",
        action="store_true",
        help="Exit 1 when any case-level difference is found",
    )

    args = parser.parse_args(argv)

    if args.command == "manifest":
        try:
            manifest = build_manifest(args.root)
        except (AssertionError, OSError, ValueError, RecursionError) as exc:
            print(f"Cannot build conformance manifest ({type(exc).__name__}): {exc}", file=sys.stderr)
            return 2
        text = json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True)
        if args.output and not _write_output(args.output, text):
            return 2
        print(text)
        return 0

    if args.command == "run":
        report = run_backend(args.root, args.backend, verbose=args.verbose)
        if args.output and not _write_output(
            args.output, json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True)
        ):
            return 2
        if args.json:
            _emit_json(report)
        else:
            _print_run_report(report, verbose=args.verbose)
        if not report["available"]:
            return 2
        return 1 if report["counts"]["failed"] or report.get("fixture_error") else 0

    if args.command == "matrix":
        backends = [b.strip() for b in args.backends.split(",") if b.strip()]
        if not backends:
            print("No backends selected")
            return 2
        report = run_matrix(args.root, backends, verbose=args.verbose)
        # --require-all makes unavailable backends count as failure for exit code.
        case_failures_ok = (
            sum(r["counts"]["failed"] for r in report["reports"]) == 0
            and not report["fixture_errors"]
        )
        ok = (case_failures_ok and report["all_available"]) if args.require_all else case_failures_ok
        report["ok"] = ok
        report["require_all"] = args.require_all
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
        if args.json:
            _emit_json(report)
        else:
            _print_matrix_report(report)
        return 0 if ok else 1

    if args.command == "diff":
        report = compare_backends(args.root, args.left, args.right)
        text = json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True)
        if args.output and not _write_output(args.output, text):
            return 2
        print(text)
        if not report["available"]:
            return 2
        if report["fixture_errors"]:
            return 1
        has_failures = bool(report["counts"]["left"]["failed"] or report["counts"]["right"]["failed"])
        if has_failures:
            return 1
        if args.fail_on_diff and report["counts"]["different"] > 0:
            return 1
        return 0

    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
