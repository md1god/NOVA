"""Command-line build driver for the experimental NOVA WebAssembly backend.

This emits a WebAssembly binary for the backend's explicitly supported Core subset.
It is not a native-code compiler or a sandbox.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
import tempfile

from .core import NovaError, load_module
from .wasm import compile_graph


def _write_output(path: str, payload: bytes, force: bool = False) -> None:
    """Atomically publish an artifact; never overwrite unless --force is explicit."""
    target = Path(path)
    parent = target.parent
    if not parent.is_dir():
        raise NovaError(f"Output directory does not exist: {parent}")
    if target.exists() and not force:
        raise NovaError(f"Output already exists: {target} (pass --force to replace it).")

    fd, temporary = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(parent))
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        if force:
            os.replace(temporary, target)
        else:
            try:
                # A hard-link is an atomic no-clobber publish on the same filesystem.
                os.link(temporary, target)
            except FileExistsError:
                raise NovaError(
                    f"Output already exists: {target} (pass --force to replace it)."
                ) from None
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="nova-build",
        description="Compile a NOVA module to the experimental WebAssembly backend.",
    )
    parser.add_argument("module", help="Path to a NOVA Text (.nova) or Core Graph JSON module")
    parser.add_argument("--graph", help="Graph to compile (defaults to the module's default graph)")
    parser.add_argument("-o", "--output", required=True, help="Output WebAssembly file")
    parser.add_argument("--force", action="store_true", help="Atomically replace an existing output file")
    args = parser.parse_args(argv)

    try:
        module = load_module(args.module)
        program = compile_graph(module, args.graph)
        _write_output(args.output, program.wasm, args.force)
    except (NovaError, OSError) as exc:
        print(f"nova-build: error: {exc}", file=sys.stderr)
        return 2

    print(
        f"built graph {program.graph!r} for wasm32: "
        f"{len(program.wasm)} bytes -> {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
