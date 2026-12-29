"""Source-tree wrapper for the installed nova-format command."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nova.formatter import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
