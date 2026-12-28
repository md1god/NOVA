#!/usr/bin/env python3
"""Print the NOVA operation catalog, or validate/replay a proposed experiment."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nova.catalog import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())