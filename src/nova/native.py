"""Experimental ahead-of-time native backend for a strict NOVA Core scalar subset.

The bootstrap backend emits portable C11 and invokes a host C compiler. It produces a
native executable, not a sandbox. Unsupported semantics are rejected before codegen.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from typing import Any

from . import core
from .core import NovaError
from .errors import ErrorCategory, ErrorCode


SUPPORTED_TYPES = {"bool", "i32"}
SUPPORTED_OPS = {
    "core.i32.add.checked", "core.i32.sub.checked", "core.i32.mul.checked",
    "core.i32.div.checked", "core.i32.rem.checked",
    "core.i32.add.wrapping", "core.i32.sub.wrapping", "core.i32.mul.wrapping",
    "core.i32.eq", "core.i32.ne", "core.i32.lt", "core.i32.le",
    "core.i32.gt", "core.i32.ge",
    "core.bool.and", "core.bool.or", "core.bool.not", "core.bool.select",
}
I32_MIN = -(2**31)
I32_MAX = 2**31 - 1
MAX_NATIVE_SOURCE_BYTES = 64 * 1024 * 1024


class NativeUnsupported(NovaError):
    """The selected graph uses semantics not implemented by this native backend."""

    unsupported_by_backend = True

    def __init__(self, message: str) -> None:
        super().__init__(
            message,
            code=ErrorCode.UNSUPPORTED_BACKEND,
            category=ErrorCategory.UNSUPPORTED,
        )


@dataclass(frozen=True)
class NativeProgram:
    source: str
    graph: str
    params: tuple[tuple[str, str], ...]
    outputs: tuple[tuple[str, str], ...]
    source_map: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class NativeBuild:
    executable: Path
    graph: str
    compiler: str
    source_bytes: int
    debug: bool = False
    link_flags: tuple[str, ...] = ()


@dataclass(frozen=True)
class NativeObject:
    path: Path
    graph: str
    compiler: str
    source_bytes: int
    debug: bool
    source_map: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class NativeLink:
    executable: Path
    compiler: str
    objects: tuple[Path, ...]
    link_flags: tuple[str, ...]


_ALLOWED_COMPILER_NAMES = frozenset({"cc", "gcc", "clang"})


def compiler_path(compiler: str | None = None) -> str | None:
    """Resolve only explicitly supported C compiler drivers (never arbitrary executables)."""
    selected = "cc" if compiler is None else compiler
    if not isinstance(selected, str) or selected not in _ALLOWED_COMPILER_NAMES:
        raise NovaError("Native compiler must be one of: cc, gcc, clang.")
    resolved = shutil.which(selected)
    if resolved is None:
        return None
    path = Path(resolved)
    try:
        info = path.stat()
        if not path.is_file() or not (info.st_mode & 0o111):
            raise NovaError("Resolved native compiler is not an executable regular file.")
        resolved_name = path.resolve(strict=True).name.lower()
        if not re.search(r"(?:^|[-_])(?:cc|gcc|clang)(?:-[0-9]+(?:[.][0-9]+)*)?(?:[.]exe)?$", resolved_name):
            raise NovaError("Resolved native compiler is not an allow-listed compiler driver.")
    except OSError:
        raise NovaError("Resolved native compiler is not safely accessible.") from None
    return str(path.resolve(strict=True))


def _c_string(value: str) -> str:
    """Encode UTF-8 bytes with fixed-width C octal escapes."""
    try:
        encoded = value.encode("utf-8")
    except UnicodeEncodeError:
        raise NovaError("Native source contains a string that is not valid Unicode.") from None
    return '"' + "".join(f"\\{byte:03o}" for byte in encoded) + '"'


def _value_type(node: dict[str, Any]) -> str:
    return node["outputs"]["value"]


def _comment_safe(value: str) -> str:
    """Keep generated C comment markers on one line and closed."""
    return (
        value.replace("*/", "* /")
        .replace("\r", " ")
        .replace("\n", " ")
        .replace("\x00", " ")
    )


_WL_PLAIN = frozenset({
    "--as-needed", "--no-as-needed", "--gc-sections", "--no-gc-sections",
    "--whole-archive", "--no-whole-archive", "--export-dynamic", "--no-undefined",
    "--build-id", "-Bstatic", "-Bdynamic", "-s", "-S", "--strip-all", "--strip-debug",
})
_WL_WITH_VALUE = {"-z": r"(?:relro|now|noexecstack)"}


def _linker_passthrough_ok(items: list[str]) -> bool:
    """Strict allow-list for -Wl,: no long-option abbreviations, no file-writing options."""
    index = 0
    while index < len(items):
        item = items[index]
        if item in _WL_PLAIN:
            index += 1
        elif item in _WL_WITH_VALUE:
            if index + 1 >= len(items):
                return False
            value = items[index + 1]
            if value.startswith("-") or not re.fullmatch(_WL_WITH_VALUE[item], value):
                return False
            index += 2
        else:
            return False
    return bool(items)


def validate_link_flags(link_flags: Any) -> tuple[str, ...]:
    """Validate allow-listed linker driver flags (no option injection)."""
    if isinstance(link_flags, (str, bytes)) or not isinstance(link_flags, (list, tuple)):
        raise NovaError("Native link flags must be a sequence of strings.")
    flags: list[str] = []
    for flag in link_flags:
        if not isinstance(flag, str) or not flag or any(ch in flag for ch in " \t\r\n\x00"):
            raise NovaError(
                f"Invalid native link flag {flag!r}: each flag must be one non-empty token."
            )
        if flag == "-pthread":
            pass
        elif flag.startswith("-l"):
            if not re.fullmatch(r"[A-Za-z0-9_+.-]+", flag[2:]):
                raise NovaError(f"Invalid native link library flag {flag!r}.")
        elif flag.startswith("-L"):
            raise NovaError(
                "Custom native library search paths (-L) are disabled; use system linker paths only."
            )
        elif flag.startswith("-Wl,"):
            items = flag[4:].split(",")
            if not _linker_passthrough_ok(items):
                raise NovaError(f"Invalid native linker pass-through flag {flag!r}.")
        else:
            raise NovaError(
                f"Unsupported native link flag {flag!r}; allowed: -l<lib>, -L<dir>, -Wl,<opts>, -pthread."
            )
        flags.append(flag)
    return tuple(flags)


def _trusted_object_roots(extra_roots: tuple[str | Path, ...] = ()) -> tuple[Path, ...]:
    """Return private, process-owned directories permitted to supply link objects."""
    roots: list[Path] = []
    for candidate in (Path.cwd(), *extra_roots):
        try:
            path = Path(candidate)
            if path.is_symlink():
                continue
            resolved = path.resolve(strict=True)
            info = resolved.stat()
        except (OSError, RuntimeError, TypeError):
            continue
        if not stat.S_ISDIR(info.st_mode):
            continue
        if hasattr(os, "geteuid") and info.st_uid != os.geteuid():
            continue
        # A group/world-writable directory is not a trusted object-input root.
        if info.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
            continue
        if resolved not in roots:
            roots.append(resolved)
    return tuple(roots)


def _validate_extra_objects(
    extra_objects: Any, *, trusted_roots: tuple[str | Path, ...] = ()
) -> tuple[Path, ...]:
    if isinstance(extra_objects, (str, bytes, Path)) or not isinstance(
        extra_objects, (list, tuple)
    ):
        raise NovaError("Native extra objects must be a sequence of object file paths.")
    if not extra_objects:
        return ()
    roots = _trusted_object_roots(trusted_roots)
    if not roots:
        raise NovaError("No private trusted directory is available for native object inputs.")
    objects: list[Path] = []
    for item in extra_objects:
        if not isinstance(item, (str, Path)) or not str(item):
            raise NovaError("Native extra object path must be a non-empty path.")
        path = Path(item)
        lexical = path if path.is_absolute() else Path.cwd() / path
        try:
            trusted_root = None
            relative = None
            for root in roots:
                try:
                    relative = lexical.relative_to(root)
                    trusted_root = root
                    break
                except ValueError:
                    continue
            if trusted_root is None or relative is None:
                raise NovaError(
                    f"Native extra object must be inside a private trusted directory: {path}"
                )
            if any(part in ("", ".", "..") for part in relative.parts):
                raise NovaError(f"Native extra object path traversal is not allowed: {path}")
            current = trusted_root
            for component in relative.parts:
                current = current / component
                if current.is_symlink():
                    raise NovaError(f"Native extra object path must not contain symlinks: {path}")
            resolved = lexical.resolve(strict=True)
            resolved.relative_to(trusted_root)
            info = resolved.stat()
        except NovaError:
            raise
        except ValueError:
            raise NovaError(f"Native extra object escapes its trusted directory: {path}") from None
        except FileNotFoundError:
            raise NovaError(f"Native extra object does not exist: {path}") from None
        except (OSError, RuntimeError):
            raise NovaError(f"Native extra object is not safely accessible: {path}") from None
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise NovaError(f"Native extra object must be a single-link regular file: {path}")
        if info.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
            raise NovaError(f"Native extra object must not be group/world-writable: {path}")
        if hasattr(os, "geteuid") and info.st_uid != os.geteuid():
            raise NovaError(f"Native extra object must be owned by the current user: {path}")
        if resolved.suffix.lower() not in {".o", ".obj"}:
            raise NovaError(f"Native extra object must use .o or .obj extension: {path}")
        objects.append(resolved)
    return tuple(objects)


def compile_graph(module: dict[str, Any], graph_name: str | None = None) -> NativeProgram:
    """Validate and lower one graph to a standalone C11 executable source."""
    orders = core.validate_module(module)
    if core.has_refinements(module):
        raise NativeUnsupported("native backend does not support refinement attributes")
    graphs = {graph["name"]: graph for graph in module["graphs"]}
    selected = core.default_graph_name(list(graphs)) if graph_name is None else graph_name
    if selected not in graphs:
        raise NovaError(f"Unknown graph {selected!r}.")
    graph = graphs[selected]

    if graph.get("capabilities"):
        raise NativeUnsupported(f"native backend does not support capabilities in graph {selected!r}")
    if graph.get("adjusted_only"):
        raise NativeUnsupported(f"native backend does not support adjusted_only in graph {selected!r}")

    nodes = {node["id"]: node for node in graph["nodes"]}
    ordered = [nodes[node_id] for node_id in orders[selected]]
    for node in ordered:
        op = node["op"]
        value_type = _value_type(node)
        if value_type not in SUPPORTED_TYPES:
            raise NativeUnsupported(
                f"native backend does not support type {value_type!r} at node {node['id']!r}"
            )
        if op not in {"core.const", "core.input"} | SUPPORTED_OPS:
            raise NativeUnsupported(
                f"native backend does not support operation {op!r} at node {node['id']!r}"
            )

    params = tuple(
        (node["id"], _value_type(node))
        for node in graph["nodes"] if node["op"] == "core.input"
    )
    outputs = []
    for name, ref in graph.get("outputs", {}).items():
        producer, _ = core._split_ref(ref, f"graph output {name}")
        outputs.append((name, _value_type(nodes[producer])))

    local = {node["id"]: f"n{index}" for index, node in enumerate(ordered)}
    lines = [
        "/* Generated by NOVA's experimental C11 native bootstrap backend. */",
        "#include <errno.h>",
        "#include <inttypes.h>",
        "#include <stdint.h>",
        "#include <stdio.h>",
        "#include <stdlib.h>",
        "#include <string.h>",
        "",
        "int main(int argc, char **argv) {",
        "  (void)argv;",
        f"  if (argc != {len(params) + 1}) {{",
        f"    fputs({_c_string(f'NOVA native: expected {len(params)} input argument(s).')}, stderr);",
        "    fputc('\\n', stderr);",
        "    return 64;",
        "  }",
    ]

    for index, (name, value_type) in enumerate(params, start=1):
        variable = local[name]
        if value_type == "bool":
            lines.extend([
                f"  int32_t {variable};",
                f"  if (strcmp(argv[{index}], \"true\") == 0 || strcmp(argv[{index}], \"1\") == 0) {variable} = 1;",
                f"  else if (strcmp(argv[{index}], \"false\") == 0 || strcmp(argv[{index}], \"0\") == 0) {variable} = 0;",
                "  else {",
                f"    fputs({_c_string(f'NOVA native: invalid bool input {name}.')}, stderr);",
                "    fputc('\\n', stderr);",
                "    return 64;",
                "  }",
            ])
        else:
            lines.extend([
                f"  int32_t {variable};",
                "  {",
                "    char *end = NULL;",
                "    errno = 0;",
                f"    long long parsed = strtoll(argv[{index}], &end, 10);",
                f"    if (errno == ERANGE || end == argv[{index}] || *end != '\\0' || parsed < {I32_MIN}LL || parsed > {I32_MAX}LL) {{",
                f"      fputs({_c_string(f'NOVA native: invalid i32 input {name}.')}, stderr);",
                "      fputc('\\n', stderr);",
                "      return 64;",
                "    }",
                f"    {variable} = (int32_t)parsed;",
                "  }",
            ])
        lines.append(f"  (void){variable};")

    block_ranges: dict[int, tuple[int, int]] = {}
    for index, node in enumerate(ordered):
        nid, op, typ = node["id"], node["op"], _value_type(node)
        dst = local[nid]
        marker_line = len(lines) + 1
        lines.append(
            f"/* nova-node: {_comment_safe(nid)} op={_comment_safe(op)} symbol={dst} */"
        )
        if op == "core.input":
            if nid in graph.get("requires", []):
                lines.extend([
                    f"  if ({dst} == 0) {{",
                    f"    fputs({_c_string(f'Graph {selected}: precondition failed: {nid}.')}, stderr);",
                    "    fputc('\\n', stderr);",
                    "    return 2;",
                    "  }",
                ])
            block_ranges[index] = (marker_line, len(lines))
            continue
        if op == "core.const":
            value = node["attributes"]["value"]
            literal = ("1" if value else "0") if typ == "bool" else str(value)
            lines.append(f"  int32_t {dst} = (int32_t)({literal});")
            lines.append(f"  (void){dst};")
            if nid in graph.get("requires", []):
                lines.extend([
                    f"  if ({dst} == 0) {{",
                    f"    fputs({_c_string(f'Graph {selected}: precondition failed: {nid}.')}, stderr);",
                    "    fputc('\\n', stderr);",
                    "    return 2;",
                    "  }",
                ])
            block_ranges[index] = (marker_line, len(lines))
            continue

        input_names = core.OPS[op][0]
        args = [local[core._split_ref(node["inputs"][key], nid)[0]] for key in input_names]
        a = args[0]
        if op in {"core.i32.add.checked", "core.i32.sub.checked", "core.i32.mul.checked"}:
            operator = {"core.i32.add.checked": "+", "core.i32.sub.checked": "-", "core.i32.mul.checked": "*"}[op]
            tmp = f"wide_{local[nid]}"
            lines.extend([
                f"  int64_t {tmp} = (int64_t){a} {operator} (int64_t){args[1]};",
                f"  if ({tmp} < INT32_MIN || {tmp} > INT32_MAX) {{",
                f"    fputs({_c_string(f'Node {nid}: checked arithmetic overflow.')}, stderr);",
                "    fputc('\\n', stderr);",
                "    return 2;",
                "  }",
                f"  int32_t {dst} = (int32_t){tmp};",
            ])
        elif op in {"core.i32.div.checked", "core.i32.rem.checked"}:
            operator = "/" if op.endswith("div.checked") else "%"
            lines.extend([
                f"  if ({args[1]} == 0) {{",
                f"    fputs({_c_string(f'Node {nid}: division by zero.')}, stderr);",
                "    fputc('\\n', stderr);",
                "    return 2;",
                "  }",
                f"  int64_t wide_{local[nid]} = (int64_t){a} {operator} (int64_t){args[1]};",
            ])
            if operator == "/":
                lines.extend([
                    f"  if (wide_{local[nid]} < INT32_MIN || wide_{local[nid]} > INT32_MAX) {{",
                    f"    fputs({_c_string(f'Node {nid}: checked arithmetic overflow.')}, stderr);",
                    "    fputc('\\n', stderr);",
                    "    return 2;",
                    "  }",
                ])
            lines.append(f"  int32_t {dst} = (int32_t)wide_{local[nid]};")
        elif op in {"core.i32.add.wrapping", "core.i32.sub.wrapping", "core.i32.mul.wrapping"}:
            operator = {"core.i32.add.wrapping": "+", "core.i32.sub.wrapping": "-", "core.i32.mul.wrapping": "*"}[op]
            bits = f"bits_{local[nid]}"
            signed = f"signed_{local[nid]}"
            lines.extend([
                f"  uint32_t {bits} = (uint32_t)((uint64_t)(uint32_t){a} {operator} (uint64_t)(uint32_t){args[1]});",
                f"  int64_t {signed} = {bits} <= INT32_MAX ? (int64_t){bits} : (int64_t){bits} - 4294967296LL;",
                f"  int32_t {dst} = (int32_t){signed};",
            ])
        elif op in {"core.i32.eq", "core.i32.ne", "core.i32.lt", "core.i32.le", "core.i32.gt", "core.i32.ge"}:
            operator = {
                "core.i32.eq": "==", "core.i32.ne": "!=", "core.i32.lt": "<",
                "core.i32.le": "<=", "core.i32.gt": ">", "core.i32.ge": ">=",
            }[op]
            lines.append(f"  int32_t {dst} = ({a} {operator} {args[1]}) ? 1 : 0;")
        elif op == "core.bool.and":
            lines.append(f"  int32_t {dst} = ({a} != 0 && {args[1]} != 0) ? 1 : 0;")
        elif op == "core.bool.or":
            lines.append(f"  int32_t {dst} = ({a} != 0 || {args[1]} != 0) ? 1 : 0;")
        elif op == "core.bool.not":
            lines.append(f"  int32_t {dst} = ({a} == 0) ? 1 : 0;")
        elif op == "core.bool.select":
            lines.append(f"  int32_t {dst} = {a} ? {args[1]} : {args[2]};")
        else:  # defensive: the explicit allow-list above is authoritative
            raise NativeUnsupported(f"native backend does not support operation {op!r}")
        lines.append(f"  (void){dst};")

        if nid in graph.get("requires", []):
            lines.extend([
                f"  if ({dst} == 0) {{",
                f"    fputs({_c_string(f'Graph {selected}: precondition failed: {nid}.')}, stderr);",
                "    fputc('\\n', stderr);",
                "    return 2;",
                "  }",
            ])
        block_ranges[index] = (marker_line, len(lines))

    for ensured in graph.get("ensures", []):
        lines.extend([
            f"  if ({local[ensured]} == 0) {{",
            f"    fputs({_c_string(f'Graph {selected}: postcondition failed: {ensured}.')}, stderr);",
            "    fputc('\\n', stderr);",
            "    return 2;",
            "  }",
        ])

    lines.append("  fputs(\"{\", stdout);")
    for index, (name, value_type) in enumerate(outputs):
        producer, _ = core._split_ref(graph["outputs"][name], name)
        if index:
            lines.append("  fputs(\",\", stdout);")
        lines.append(f"  fputs({_c_string(json.dumps(name, ensure_ascii=False))}, stdout);")
        lines.append("  fputs(\":\", stdout);")
        if value_type == "bool":
            lines.append(f"  fputs({local[producer]} ? \"true\" : \"false\", stdout);")
        else:
            lines.append(f"  printf(\"%\" PRId32, {local[producer]});")
    lines.extend(["  fputs(\"}\\n\", stdout);", "  return 0;", "}", ""])

    generated = "\n".join(lines)
    if len(generated.encode("utf-8")) > MAX_NATIVE_SOURCE_BYTES:
        raise NativeUnsupported(
            f"generated C source exceeds the {MAX_NATIVE_SOURCE_BYTES}-byte native backend limit"
        )
    mappings = []
    for index, node in enumerate(ordered):
        nid = node["id"]
        start, end = block_ranges[index]
        mappings.append({
            "source_node": nid,
            "op": node["op"],
            "c_symbol": local[nid],
            "c_start_line": start,
            "c_end_line": end,
            "c_line_numbers": list(range(start, end + 1)),
            "inputs": dict(node.get("inputs", {})),
            "outputs": dict(node.get("outputs", {})),
            "attributes": dict(node.get("attributes", {})),
        })
    source_map = {
        "format": "nova.native-source-map/0.1",
        "graph": selected,
        "backend": "c-reference",
        "generated": "module.c",
        "c_source_lines": len(generated.splitlines()),
        "mappings": mappings,
    }
    return NativeProgram(generated, selected, params, tuple(outputs), source_map)


def build_source_map(module: dict[str, Any], graph_name: str | None = None) -> dict[str, Any]:
    """Return the generated-C to graph-node source map for a native program."""
    return dict(compile_graph(module, graph_name).source_map)


def write_source_map(path: str | Path, source_map: dict[str, Any]) -> Path:
    """Write a native source map as UTF-8 JSON."""
    target = Path(path)
    target.write_text(
        json.dumps(source_map, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return target


def _compiler_driver(compiler: str | None) -> str:
    cc = compiler_path(compiler)
    if cc is None:
        raise NovaError(
            f"No host C compiler found for {compiler or 'cc'!r}; install GCC/Clang or pass --compiler."
        )
    return cc


def _check_timeout(timeout: Any) -> int:
    if type(timeout) is not int or timeout <= 0:
        raise NovaError("Native compiler timeout must be a positive integer.")
    return timeout


def _run_tool(command: list[str], timeout: int, label: str) -> None:
    try:
        result = subprocess.run(
            command, capture_output=True, text=True, timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired:
        raise NovaError(f"Native {label} exceeded the {timeout}-second timeout.") from None
    except OSError as exc:
        raise NovaError(f"Could not start native compiler: {str(exc)[:300]}") from None
    if result.returncode != 0:
        detail = (
            result.stderr or result.stdout or f"{label} returned a non-zero status"
        ).strip()
        raise NovaError(f"Native {label} failed (exit {result.returncode}): {detail[-4000:]}")


def _publish_artifact(temp_path: Path, target: Path, force: bool, kind: str) -> None:
    try:
        if force:
            os.replace(temp_path, target)
        else:
            try:
                os.link(temp_path, target)
            except FileExistsError:
                raise NovaError(
                    f"Output already exists: {target} (pass --force to replace it)."
                ) from None
    except OSError as exc:
        raise NovaError(f"Could not publish native {kind}: {str(exc)[:300]}") from None


def _check_output_target(output: str | Path, force: bool) -> Path:
    target = Path(output)
    parent = target.parent
    if not parent.is_dir():
        raise NovaError(f"Output directory does not exist: {parent}")
    if os.path.lexists(target) and not force:
        raise NovaError(f"Output already exists: {target} (pass --force to replace it).")
    return target


def compile_object(
    module: dict[str, Any],
    output: str | Path,
    graph_name: str | None = None,
    *,
    compiler: str | None = None,
    force: bool = False,
    timeout: int = 120,
    debug: bool = False,
) -> NativeObject:
    """Compile a graph to a relocatable object file (optionally with debug symbols)."""
    timeout = _check_timeout(timeout)
    if not isinstance(debug, bool):
        raise NovaError("Native debug flag must be a boolean.")
    program = compile_graph(module, graph_name)
    cc = _compiler_driver(compiler)
    target = _check_output_target(output, force)
    compile_flags = ["-std=c11", "-O2"]
    if debug:
        compile_flags.append("-g")
    compile_flags.extend(["-Wall", "-Wextra", "-Werror", "-pedantic", "-c"])
    with tempfile.TemporaryDirectory(prefix=".nova-native-", dir=str(target.parent)) as temporary:
        work = Path(temporary)
        source_path = work / "module.c"
        object_path = work / "module.o"
        source_path.write_text(program.source, encoding="utf-8")
        _run_tool(
            [cc, *compile_flags, str(source_path), "-o", str(object_path)],
            timeout,
            "compiler",
        )
        _publish_artifact(object_path, target, force, "object")
    return NativeObject(
        target, program.graph, cc, len(program.source.encode("utf-8")), debug,
        dict(program.source_map),
    )


def link_objects(
    objects: list[str | Path] | tuple[str | Path, ...],
    output: str | Path,
    *,
    compiler: str | None = None,
    force: bool = False,
    timeout: int = 120,
    link_flags: tuple[str, ...] | list[str] = (),
) -> NativeLink:
    """Link object files with the host compiler driver into an executable."""
    timeout = _check_timeout(timeout)
    flags = validate_link_flags(link_flags)
    cc = _compiler_driver(compiler)
    target = _check_output_target(output, force)
    object_paths = _validate_extra_objects(objects, trusted_roots=(target.parent,))
    if not object_paths:
        raise NovaError("Native linker requires at least one object file.")
    with tempfile.TemporaryDirectory(prefix=".nova-native-", dir=str(target.parent)) as temporary:
        work = Path(temporary)
        binary_path = work / ("program.exe" if os.name == "nt" else "program")
        command = [cc, *map(str, object_paths), "-o", str(binary_path), *flags]
        _run_tool(command, timeout, "linker")
        _publish_artifact(binary_path, target, force, "executable")
    return NativeLink(target, cc, object_paths, flags)


def build_executable(
    module: dict[str, Any],
    output: str | Path,
    graph_name: str | None = None,
    compiler: str | None = None,
    force: bool = False,
    timeout: int = 120,
    *,
    debug: bool = False,
    link_flags: tuple[str, ...] | list[str] = (),
    extra_objects: tuple[str | Path, ...] | list[str | Path] = (),
) -> NativeBuild:
    """Compile and link a graph to a host-native executable and publish it atomically."""
    timeout = _check_timeout(timeout)
    if not isinstance(debug, bool):
        raise NovaError("Native debug flag must be a boolean.")
    program = compile_graph(module, graph_name)
    flags = validate_link_flags(link_flags)
    cc = _compiler_driver(compiler)
    target = _check_output_target(output, force)
    extra = _validate_extra_objects(extra_objects, trusted_roots=(target.parent,))
    compile_flags = ["-std=c11", "-O2"]
    if debug:
        compile_flags.append("-g")
    compile_flags.extend(["-Wall", "-Wextra", "-Werror", "-pedantic", "-c"])
    with tempfile.TemporaryDirectory(prefix=".nova-native-", dir=str(target.parent)) as temporary:
        work = Path(temporary)
        source_path = work / "module.c"
        object_path = work / "module.o"
        binary_path = work / ("program.exe" if os.name == "nt" else "program")
        source_path.write_text(program.source, encoding="utf-8")
        _run_tool(
            [cc, *compile_flags, str(source_path), "-o", str(object_path)],
            timeout,
            "compiler",
        )
        command = [
            cc, str(object_path), *map(str, extra), "-o", str(binary_path), *flags,
        ]
        _run_tool(command, timeout, "linker")
        _publish_artifact(binary_path, target, force, "executable")
    return NativeBuild(
        target, program.graph, cc, len(program.source.encode("utf-8")), debug, flags
    )


def execute_module_native(
    module: dict[str, Any],
    graph_name: str | None = None,
    capabilities: dict[str, Any] | None = None,
    inputs: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute the supported scalar subset using a temporary host-native binary.

    This adapter is for differential conformance, not a persistent runtime. Unsupported
    graph semantics raise NativeUnsupported so the harness reports them as skipped.
    """
    del capabilities  # Graphs declaring capabilities/effects are rejected by compile_graph.
    program = compile_graph(module, graph_name)
    graphs = {graph["name"]: graph for graph in module["graphs"]}
    graph = graphs[program.graph]
    bound = core.bind_inputs(graph, inputs, core.DEFAULT_LIMITS)

    with tempfile.TemporaryDirectory(prefix="nova-native-conformance-") as directory:
        executable = Path(directory) / ("nova-program.exe" if os.name == "nt" else "nova-program")
        build_executable(module, executable, graph_name=program.graph)
        arguments: list[str] = []
        for name, value_type in program.params:
            value = bound[name]
            arguments.append(("true" if value else "false") if value_type == "bool" else str(value))
        try:
            result = subprocess.run(
                [str(executable), *arguments],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise NovaError(
                "Native conformance executable exceeded the 10-second runtime timeout.",
                code=ErrorCode.EXECUTION_ERROR,
                category=ErrorCategory.EXECUTION,
            ) from None
        except OSError as exc:
            raise NovaError(
                f"Could not run native conformance executable: {str(exc)[:300]}",
                code=ErrorCode.EXECUTION_ERROR,
                category=ErrorCategory.EXECUTION,
            ) from None

    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        if not detail:
            detail = f"Native executable exited with status {result.returncode}."
        # Keep human-readable runtime errors for fixture matching. The full C6 payload
        # contract is intentionally tracked separately.
        raise NovaError(
            detail,
            code=ErrorCode.EXECUTION_ERROR,
            category=ErrorCategory.EXECUTION,
        )
    try:
        output = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise NovaError(
            f"Native executable returned invalid JSON output: {exc.msg}.",
            code=ErrorCode.EXECUTION_ERROR,
            category=ErrorCategory.EXECUTION,
        ) from None
    if not isinstance(output, dict):
        raise NovaError(
            "Native executable output must be a JSON object.",
            code=ErrorCode.EXECUTION_ERROR,
            category=ErrorCategory.EXECUTION,
        )
    return output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="nova-native",
        description="Compile a NOVA module to an experimental host-native executable.",
    )
    parser.add_argument("module", help="Path to a NOVA Text (.nova) or Core Graph JSON module")
    parser.add_argument("--graph", help="Graph to compile (defaults to main when present)")
    parser.add_argument("-o", "--output", required=True, help="Output executable path")
    parser.add_argument("--compiler", help="Host C compiler executable (default: cc)")
    parser.add_argument("--force", action="store_true", help="Atomically replace an existing output")
    parser.add_argument("--debug", action="store_true", help="Emit debug symbols (-g)")
    parser.add_argument(
        "--emit-object", action="store_true",
        help="Compile to a relocatable object file instead of linking an executable",
    )
    parser.add_argument(
        "--link-flag", action="append", default=[],
        help="Allow-listed linker flag (-l<system-lib>, -Wl,<safe-opts>, -pthread); repeatable",
    )
    parser.add_argument(
        "--source-map", help="Write the generated-C to graph-node source map JSON here",
    )
    args = parser.parse_args(argv)
    try:
        module = core.load_module(args.module)
        if args.emit_object:
            result = compile_object(
                module, args.output, graph_name=args.graph, compiler=args.compiler,
                force=args.force, debug=args.debug,
            )
            if args.source_map:
                write_source_map(args.source_map, result.source_map)
            print(
                f"built native object for graph {result.graph!r} using {result.compiler} "
                f"({result.source_bytes} bytes of generated C) -> {result.path}"
            )
            return 0
        result = build_executable(
            module, args.output, graph_name=args.graph, compiler=args.compiler,
            force=args.force, debug=args.debug, link_flags=tuple(args.link_flag),
        )
        if args.source_map:
            write_source_map(args.source_map, build_source_map(module, result.graph))
    except (NovaError, OSError) as exc:
        print(f"nova-native: error: {exc}", file=sys.stderr)
        return 2
    print(
        f"built native executable for graph {result.graph!r} using {result.compiler} "
        f"({result.source_bytes} bytes of generated C) -> {result.executable}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
