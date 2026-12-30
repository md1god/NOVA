"""Incremental verification: skip re-checking inputs whose content has not changed.

A check result is stored under a key that is the SHA-256 of everything the result can
depend on: the check kind, the exact bytes of the checked file, the options, and a
stamp of the NOVA implementation itself (the hash of every ``src/nova/*.py`` file).
Changing the file, the options or any implementation file therefore changes the key,
so an old entry is never used for new inputs.

Rules that keep the cache from hiding a failure:

* a failing result is cached as a failing result; only a check that raises is not cached;
* every entry records its own key and the digest of its result; a damaged, truncated or
  mismatched entry is a miss, never a pass;
* ``force=True`` ignores the cache and re-runs everything;
* ``audit`` re-runs a seeded sample of cache hits in full and reports any difference.

This is a speed-up for repeated checks. It is not a proof: a hit means "the same inputs
gave this answer before", checked only as far as the audit sample goes.

Usage: python -m nova.incremental {validate|replay|conformance} PATH [PATH ...] [--cache DIR] [--full] [--audit N] [--seed S]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

from .conformance import Skipped, backend_executor, load_cases, run_case
from .core import NovaError, load_module, validate_module
from .receipt import canonical, verify_receipt

FORMAT = "nova.incremental/0.1"
DEFAULT_CACHE = ".nova-cache"
MAX_ENTRY_BYTES = 1_000_000


def runtime_environment() -> dict[str, str]:
    """Versions of everything outside ``src/nova`` that can change a check result."""
    found = {"python": sys.version, "platform": sys.platform}
    for name, tool in (("node", shutil.which("node")), ("cc", shutil.which("cc"))):
        try:
            found[name] = subprocess.run([tool, "--version"], capture_output=True, text=True, timeout=30,
                                         check=True).stdout if tool else "absent"
        except (OSError, subprocess.SubprocessError):
            found[name] = "unknown"
    return found


def implementation_stamp(package_dir: Path | None = None,
                         environment: dict[str, str] | None = None) -> str:
    """Hash of every NOVA source file and the runtime versions; any change invalidates all entries."""
    root = package_dir or Path(__file__).resolve().parent
    digest = hashlib.sha256()
    for path in sorted(root.glob("*.py")):
        digest.update(path.name.encode("utf-8") + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    digest.update(canonical(runtime_environment() if environment is None else environment).encode("utf-8"))
    return digest.hexdigest()


def check_key(kind: str, content: bytes, options: dict[str, Any] | None, stamp: str) -> str:
    body = {"format": FORMAT, "kind": kind, "content": hashlib.sha256(content).hexdigest(),
            "options": options or {}, "stamp": stamp}
    return hashlib.sha256(canonical(body).encode("utf-8")).hexdigest()


class IncrementalChecker:
    def __init__(self, cache_dir: Path | str = DEFAULT_CACHE, *, force: bool = False,
                 stamp: str | None = None) -> None:
        self.cache_dir = Path(cache_dir)
        self.force = bool(force)
        self.stamp = stamp or implementation_stamp()
        self.hits = 0
        self.misses = 0

    def _entry_path(self, key: str) -> Path:
        return self.cache_dir / key[:2] / f"{key}.json"

    def _read(self, key: str) -> Any:
        """Return ``(result,)`` for a valid entry, or ``None`` for any kind of miss."""
        path = self._entry_path(key)
        try:
            if path.stat().st_size > MAX_ENTRY_BYTES:
                return None
            entry = json.loads(path.read_text("utf-8"))
            result = entry["result"]
            if entry["key"] != key or entry["format"] != FORMAT:
                return None
            if entry["result_sha256"] != hashlib.sha256(canonical(result).encode("utf-8")).hexdigest():
                return None
            return (result,)
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _write(self, key: str, result: Any) -> None:
        path = self._entry_path(key)
        entry = {"format": FORMAT, "key": key, "result": result,
                 "result_sha256": hashlib.sha256(canonical(result).encode("utf-8")).hexdigest()}
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(entry, sort_keys=True), "utf-8")
            temporary.replace(path)
        except OSError:
            pass  # an unwritable cache only costs speed

    def run(self, kind: str, path: Path | str, check: Callable[[Path], Any],
            options: dict[str, Any] | None = None) -> tuple[Any, bool]:
        """Return ``(result, hit)``. ``check`` must return a JSON-safe, deterministic value."""
        target = Path(path)
        key = check_key(kind, target.read_bytes(), options, self.stamp)
        if not self.force:
            cached = self._read(key)
            if cached is not None:
                self.hits += 1
                return cached[0], True
        result = check(target)
        canonical(result)  # refuse values that cannot be stored exactly
        self.misses += 1
        self._write(key, result)
        return result, False

    def audit(self, kind: str, paths: list[Path | str], check: Callable[[Path], Any],
              options: dict[str, Any] | None = None, *, sample: int = 0, seed: int = 0) -> list[dict[str, Any]]:
        """Re-run a seeded sample of cached items in full; return every difference found."""
        chosen = list(paths)
        random.Random(seed).shuffle(chosen)
        problems = []
        for item in chosen[:max(0, sample)]:
            target = Path(item)
            cached = self._read(check_key(kind, target.read_bytes(), options, self.stamp))
            if cached is None:
                continue
            fresh = check(target)
            if canonical(fresh) != canonical(cached[0]):
                problems.append({"path": str(target), "cached": cached[0], "fresh": fresh})
        return problems


def validate_file(path: Path) -> dict[str, Any]:
    """The check used by the CLI: ``ok`` is true only if loading and validation raise nothing."""
    try:
        module = load_module(path)
        report = validate_module(module)
    except NovaError as error:
        return {"ok": False, "error": error.to_dict()}
    return {"ok": True, "graphs": {key: list(value) for key, value in report.items()}}


def replay_file(path: Path) -> dict[str, Any]:
    """Receipt verification (which replays the graph); ``ok`` only when there are no problems."""
    try:
        problems = verify_receipt(json.loads(path.read_text("utf-8")))
    except NovaError as error:
        problems = [str(error)]
    return {"ok": not problems, "problems": problems}


def _case_result(case: Any, execute: Callable[..., dict]) -> dict[str, str]:
    try:
        run_case(case, execute)
    except Skipped as error:
        return {"status": "skip", "detail": str(error)}
    except AssertionError as error:
        return {"status": "fail", "detail": str(error)}
    return {"status": "pass", "detail": ""}


def run_conformance(checker: IncrementalChecker, root: Path | str, backend: str) -> list[dict[str, str]]:
    """Run the fixtures, reusing results for cases whose source and expectation are unchanged."""
    execute = backend_executor(backend)
    results = []
    for case in load_cases(root):
        options = {"backend": backend, "name": case.name, "kind": case.kind,
                   # fixtures may hold inf/nan, which the canonical form refuses, so key on a digest
                   "expected": hashlib.sha256(json.dumps(case.expected, sort_keys=True).encode("utf-8")).hexdigest()}
        result, _ = checker.run("conformance", case.path, lambda _path: _case_result(case, execute), options)
        results.append({"case": f"{case.kind}/{case.name}", **result})
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m nova.incremental")
    parser.add_argument("command", choices=["validate", "replay", "conformance"])
    parser.add_argument("files", nargs="+", help="graph files, receipt files, or one fixture directory")
    parser.add_argument("--backend", choices=("interpreter", "python", "wasm", "native"), default="interpreter")
    parser.add_argument("--cache", default=DEFAULT_CACHE)
    parser.add_argument("--full", action="store_true", help="ignore the cache and re-run every check")
    parser.add_argument("--audit", type=int, default=0, help="re-run N cached items in full and compare")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)
    checker = IncrementalChecker(args.cache, force=args.full)
    failed = 0
    if args.command == "conformance":
        if args.audit:
            parser.error("--audit is not available for conformance; use --full")
        try:
            results = run_conformance(checker, args.files[0], args.backend)
        except (AssertionError, NovaError, OSError, ValueError) as error:
            print(f"Cannot run conformance: {error}")
            return 2
        counts = {state: sum(r["status"] == state for r in results) for state in ("pass", "skip", "fail")}
        for item in results:
            if item["status"] == "fail":
                print(f"FAIL {item['case']}: {item['detail']}")
        print(f"pass={counts['pass']} skip={counts['skip']} fail={counts['fail']} "
              f"hits={checker.hits} misses={checker.misses}")
        return 1 if counts["fail"] or not results else 0
    check = validate_file if args.command == "validate" else replay_file
    for name in args.files:
        result, hit = checker.run(args.command, name, check)
        failed += 0 if result["ok"] else 1
        print(f"{'cached' if hit else 'checked'} {'ok' if result['ok'] else 'FAIL'} {name}")
    problems = checker.audit(args.command, args.files, check, sample=args.audit, seed=args.seed)
    for problem in problems:
        print(f"AUDIT MISMATCH {problem['path']}", file=sys.stderr)
    print(f"hits={checker.hits} misses={checker.misses} failed={failed}")
    return 1 if failed or problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
