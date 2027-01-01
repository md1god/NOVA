#!/usr/bin/env python3
from __future__ import annotations
import argparse, hashlib, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nova.evidence_ledger import EvidenceEntry, build_ledger


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--add", action="append", default=[], help="kind:path[:claim]")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    entries = []
    for i, spec in enumerate(args.add, 1):
        kind, path, *rest = spec.split(":", 2)
        claim = rest[0] if rest else ""
        p = Path(path)
        entries.append(EvidenceEntry(id=f"e{i}", kind=kind, path=path, sha256=sha256_file(p), claim=claim))
    ledger = build_ledger(entries, name=args.name)
    text = json.dumps(ledger, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
