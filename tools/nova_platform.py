#!/usr/bin/env python3
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nova.platform_apis import concurrent_map, db_roundtrip, fs_roundtrip, http_get_json, platform_info, run_async_map, tcp_echo_roundtrip


def main(argv):
    ap = argparse.ArgumentParser(prog="nova_platform.py", description="NOVA platform/stdlib API slice")
    ap.add_argument("cmd", choices=["networking", "async-concurrency", "database", "platform", "all"])
    ap.add_argument("--db", default=None)
    ap.add_argument("--fs", default=None)
    args = ap.parse_args(argv[1:])
    out = {}
    if args.cmd in ("networking", "all"):
        out["networking"] = {
            "tcp_echo": tcp_echo_roundtrip(b"ping").decode(),
            "http": http_get_json(),
        }
    if args.cmd in ("async-concurrency", "all"):
        out["async_concurrency"] = {
            "async_map": run_async_map(lambda x: x * 2, [1, 2, 3]),
            "concurrent_map": concurrent_map(lambda x: x + 1, [1, 2, 3]),
        }
    if args.cmd in ("database", "all"):
        db = args.db or ":memory:"
        out["database"] = db_roundtrip(db)
    if args.cmd in ("platform", "all"):
        info = platform_info()
        out["platform"] = {"os": info["os"], "python": info["python"], "pid": info["pid"] > 0}
        if args.fs:
            out["platform"]["fs"] = fs_roundtrip(args.fs, "hello")
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))