#!/usr/bin/env python3
"""Build standalone CLI executable artifacts (U4-4).

Builds:
- Linux: zipapp executable (`nova`) using stdlib zipapp (no pip).
- Windows: .cmd launcher (`nova.cmd`) that runs python -m nova.cli.
macOS/AArch64 not built here (no validated machine).
"""
from __future__ import annotations
import argparse, os, stat, zipapp
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build_linux_zipapp(out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "nova"
    zipapp.create_archive(str(ROOT / "src"), target=str(target), interpreter="/usr/bin/env python3", main="nova.cli:main")
    mode = target.stat().st_mode
    target.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return target


def build_windows_launcher(out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "nova.cmd"
    target.write_text("@echo off\r\npython -m nova.cli %*\r\n", encoding="utf-8")
    return target


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "dist"))
    args = ap.parse_args(argv)
    out = Path(args.out)
    print(build_linux_zipapp(out))
    print(build_windows_launcher(out))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
