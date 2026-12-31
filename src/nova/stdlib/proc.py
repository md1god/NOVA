from __future__ import annotations
import subprocess, sys

def run(cmd: list[str], *, timeout: int = 10) -> dict:
    p=subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return {'returncode': p.returncode, 'stdout': p.stdout, 'stderr': p.stderr}
