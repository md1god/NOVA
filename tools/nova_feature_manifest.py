#!/usr/bin/env python3
"""Generate the machine-readable NOVA feature/status manifest.

The manifest is derived from implementation and conformance evidence in this
repository. It is deterministic for a given checkout.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from nova.catalog import build_catalog  # noqa: E402

FORMAT = "nova.feature-status-manifest/0.1"


def _conformance_evidence(root: Path) -> dict[str, Any]:
    base = root / "conformance"
    valid = sorted(p.relative_to(base).as_posix() for p in (base / "valid").rglob("*.nova")) if (base / "valid").is_dir() else []
    invalid = sorted(p.relative_to(base).as_posix() for p in (base / "invalid").rglob("*.nova")) if (base / "invalid").is_dir() else []
    return {
        "valid_cases": len(valid),
        "invalid_cases": len(invalid),
        "total_cases": len(valid) + len(invalid),
        "valid_paths": valid,
        "invalid_paths": invalid,
    }


def _roadmap_evidence(root: Path) -> dict[str, Any]:
    changes = root / "docs" / "changes"
    notes = sorted(p.stem for p in changes.glob("*.md")) if changes.is_dir() else []
    complete = []
    partial = []
    for name in notes:
        text = (changes / f"{name}.md").read_text(encoding="utf-8", errors="replace")
        status = ""
        for line in text.splitlines():
            if line.startswith("STATUS:"):
                status = line.strip()
        if status == "STATUS: complete":
            complete.append(name)
        elif status == "STATUS: partial":
            partial.append(name)
    return {
        "change_notes": len(notes),
        "complete_notes": sorted(complete),
        "partial_notes": sorted(partial),
    }


def build_manifest(root: Path | None = None) -> dict[str, Any]:
    root = Path(root) if root is not None else ROOT
    catalog = build_catalog()
    conformance = _conformance_evidence(root)
    roadmap = _roadmap_evidence(root)
    domains: dict[str, int] = {}
    experiment_ops = 0
    for op in catalog["operations"]:
        domains[op["domain"]] = domains.get(op["domain"], 0) + 1
        if "experiment_kind" in op:
            experiment_ops += 1
    return {
        "format": FORMAT,
        "evidence": {
            "implementation": {
                "source": "src/nova catalog/ops registries",
                "operation_count": len(catalog["operations"]),
                "experiment_operation_count": experiment_ops,
                "domains": {k: domains[k] for k in sorted(domains)},
                "catalog_format": catalog["format"],
                "catalog_sources": catalog["source"],
            },
            "conformance": {
                "source": "conformance/valid and conformance/invalid",
                **conformance,
            },
            "roadmap_notes": {
                "source": "docs/changes/*.md STATUS lines",
                **roadmap,
            },
        },
        "status": {
            "core_ops_registered": len(catalog["operations"]),
            "conformance_corpus_cases": conformance["total_cases"],
            "change_notes_complete": len(roadmap["complete_notes"]),
            "change_notes_partial": len(roadmap["partial_notes"]),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(ROOT), help="Repository root")
    parser.add_argument("--output", help="Write manifest JSON to this path")
    parser.add_argument("--check", action="store_true", help="Fail if --output differs from generated manifest")
    args = parser.parse_args(argv)
    manifest = build_manifest(Path(args.root))
    rendered = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        out = Path(args.output)
        if args.check:
            existing = out.read_text(encoding="utf-8") if out.exists() else ""
            if existing != rendered:
                sys.stderr.write(f"feature manifest is out of date: {out}\n")
                return 1
            return 0
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

