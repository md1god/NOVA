#!/usr/bin/env python3
"""Backward-compatible wrapper for the `nova test` CLI command."""
import sys

from nova.cli import main


if __name__ == "__main__":
    sys.argv = [sys.argv[0], "test", *sys.argv[1:]]
    raise SystemExit(main())
