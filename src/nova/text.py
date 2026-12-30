"""NOVA Text v0.1: a deliberately small, line-oriented syntax that lowers to Core Graph JSON.

    module addition_demo

    graph main {
      left: i32 = const 19
      right: i32 = const 23
      sum: i32 = core.i32.add.checked(left: left, right: right)
      out answer = sum
    }

Rules:
- ``#`` starts a comment. One statement per line.
- ``input name: type`` declares a graph input (i32 or bool) that the caller supplies at run time;
  other nodes refer to it by ``name`` like any node.
- ``name: type = const VALUE`` declares a constant (integers, floats, true/false).
- ``name: type = op.name(input: node, ...)`` declares an operation node (version 1).
  An argument value is a node id (the ``value`` output is implied) or ``node.output``.
- Experimental ``core.region.if`` calls may include ``@then: GRAPH`` and ``@else: GRAPH`` attributes; these are stored separately from the operation's explicit input references.
- ``capability NAME: Domain.Access`` (inside a graph) requests an authority. It grants nothing;
  the execution environment decides what to hand over.
- ``name: type = op(...) using NAME`` binds an effectful operation to a requested capability.
- ``out name = ref`` exposes a graph output.
- ``require NODE`` / ``ensure NODE`` (inside a graph) declare a contract on a bool node: a ``require`` aborts
  with "precondition failed" as soon as its value is false; an ``ensure`` aborts with "postcondition failed"
  after all nodes ran and before any output is returned. Contracts never change a result, they only stop it.
- ``type Name = i32 between LOW and HIGH`` (before the first graph; ``i32`` or ``i64``, bounds inclusive)
  declares a refined integer type for ``input``, ``const`` and operation results. A constant outside the
  bounds is a parse error. Inputs and results become ordinary ``require`` nodes, so a value outside the
  bounds stops the run with "precondition failed". These are run-time checks, not proofs.
- ``repeat i in A..B {`` ... ``}`` (inside a graph; half-open, literal integer bounds, nesting up to
  4) is a compile-time unrolling macro: the body is emitted once per ``i``, with ``{i}``, ``{i+1}``
  or ``{i-2}`` replaced by the number. It adds no runtime construct: the result is an ordinary
  finite graph, so node limits still apply (at most 250,000 expanded lines).
The parser only produces a graph; all semantic checks stay in ``validate_module``.
Language reference: docs/NOVA-LANGUAGE.md (grammar/limits/lowering; matches this parser).
Unknown statements are syntax errors (``capability`` and ``using`` are supported; see above).
"""
from __future__ import annotations

import json
import math
import re
from typing import Any

from .errors import NovaError
from . import regions
from .loops import MAX_ITERS_LIMIT
from .refinement import RefinementType, check_value

_IDENT = r"[A-Za-z_][A-Za-z0-9_]*"
_TYPE = rf"{_IDENT}(?:\[\])?"  # e.g. i32, f64, f64[]
_QUALIFIED = rf"{_IDENT}(?:\.{_IDENT})*"
_MODULE = re.compile(rf"^module\s+({_IDENT})$")
_GRAPH = re.compile(rf"^graph\s+({_IDENT})\s*\{{$")
_ADJUSTED = re.compile(r"^adjusted_only$")
_CONTRACT = re.compile(rf"^(require|ensure)\s+({_IDENT})$")
_OUT = re.compile(rf"^out\s+({_IDENT})\s*=\s*({_IDENT}(?:\.{_IDENT})?)$")
_CONST = re.compile(rf"^({_IDENT})\s*:\s*({_TYPE})\s*=\s*const\s+(.+)$")
_NODE = re.compile(rf"^({_IDENT})\s*:\s*({_TYPE})\s*=\s*({_QUALIFIED})\s*\(([^()]*)\)(?:\s+using\s+({_IDENT}))?$")
_INPUT = re.compile(rf"^input\s+({_IDENT})\s*:\s*({_TYPE})$")
_REFINEMENT = re.compile(
    rf"^type\s+({_IDENT})\s*=\s*(i32|i64)\s+between\s+([+-]?[0-9]{{1,20}})\s+and\s+([+-]?[0-9]{{1,20}})$")
MAX_REFINEMENTS = 256
_CAPABILITY = re.compile(rf"^capability\s+({_IDENT})\s*:\s*({_IDENT}\.{_IDENT})$")
_INT = re.compile(r"^[+-]?(?:0|[1-9][0-9]*)$")
_FLOAT = re.compile(r"^[+-]?(?:[0-9]+\.[0-9]+|[0-9]+(?:\.[0-9]+)?[eE][+-]?[0-9]+)$")


_REPEAT = re.compile(r"^repeat\s+([A-Za-z_][A-Za-z0-9_]*)\s+in\s+(-?[0-9]{1,7})\s*\.\.\s*(-?[0-9]{1,7})\s*\{$")
_SUBST = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)(?:([+-])([0-9]{1,7}))?\}")
MAX_EXPANDED_LINES = 250_000
MAX_REPEAT_WORK_UNITS = 1_000_000
MAX_REPEAT_DEPTH = 4
MAX_TEXT_SOURCE_BYTES = 64 * 1024 * 1024
MAX_SOURCE_LINES = MAX_EXPANDED_LINES
MAX_LITERAL_ELEMENTS = 1_000_000
MAX_LITERAL_DEPTH = 16
MAX_NODE_ARGUMENTS = 64


def _error(line_no: int, message: str) -> NovaError:
    return NovaError(f"NOVA Text line {line_no}: {message}")


def _utf8_within_limit(source: str, limit: int) -> bool | None:
    """Count UTF-8 bytes without allocating an encoded copy of the source.

    Return None for lone surrogate code points, False when the limit is crossed,
    and True when the complete source fits.
    """
    total = 0
    for char in source:
        codepoint = ord(char)
        if 0xD800 <= codepoint <= 0xDFFF:
            return None
        if codepoint <= 0x7F:
            total += 1
        elif codepoint <= 0x7FF:
            total += 2
        elif codepoint <= 0xFFFF:
            total += 3
        else:
            total += 4
        if total > limit:
            return False
    return True


def _literal(raw: str, line_no: int, depth: int = 0) -> Any:
    if depth > MAX_LITERAL_DEPTH:
        raise _error(line_no, f"literal nesting exceeds {MAX_LITERAL_DEPTH} levels.")
    if raw.startswith("["):
        if not raw.endswith("]"):
            raise _error(line_no, "array literal is missing its closing ']'.")
        body = raw[1:-1].strip()
        if not body:
            return []
        # Core v0.1 constants are flat arrays (f64[]/bytes), not nested tensors.
        # Check the count before splitting so a short comma bomb cannot allocate
        # millions of temporary substrings before the semantic array limit runs.
        if "[" in body or "]" in body:
            raise _error(line_no, "nested array literals are not supported.")
        element_count = body.count(",") + 1
        if element_count > MAX_LITERAL_ELEMENTS:
            raise _error(
                line_no, f"array literal exceeds {MAX_LITERAL_ELEMENTS} elements."
            )

        def parts():
            start = 0
            for index, char in enumerate(body):
                if char == ",":
                    yield body[start:index]
                    start = index + 1
            yield body[start:]

        return [_literal(part.strip(), line_no, depth + 1) for part in parts()]
    if raw.startswith('"'):
        try:
            value = json.loads(raw)
        except Exception as exc:
            raise _error(line_no, f"invalid string literal {raw!r}.") from exc
        if not isinstance(value, str):
            raise _error(line_no, f"invalid string literal {raw!r}.")
        return value
    if raw == "true":
        return True
    if raw == "false":
        return False
    if _INT.match(raw):
        if len(raw) > 40:  # no supported integer type is this wide; avoid huge-int conversion
            raise _error(line_no, "integer constant is out of range for every supported type.")
        return int(raw)
    if _FLOAT.match(raw):
        value = float(raw)
        if not math.isfinite(value):
            raise _error(line_no, "float constant must be finite.")
        return value
    raise _error(line_no, f"invalid constant literal {raw!r}.")

def _arguments(raw: str, line_no: int) -> dict[str, str]:
    inputs: dict[str, str] = {}
    if not raw.strip():
        return inputs
    if raw.count(",") + 1 > MAX_NODE_ARGUMENTS:
        raise _error(line_no, f"node has more than {MAX_NODE_ARGUMENTS} arguments.")
    for part in raw.split(","):
        match = re.match(rf"^\s*({_IDENT})\s*:\s*({_IDENT}(?:\.{_IDENT})?)\s*$", part)
        if not match:
            raise _error(line_no, f"invalid argument {part.strip()!r}; expected name: node or name: node.output.")
        name, ref = match.groups()
        if name in inputs:
            raise _error(line_no, f"duplicate argument {name!r}.")
        inputs[name] = ref if "." in ref else ref + ".value"
    return inputs


# Everything up to the first "#" that is outside a string literal.
_CODE = re.compile(r'(?:[^"#]|"(?:[^"\\]|\\.)*")*')


def _strip_comment(line: str) -> str:
    code = _CODE.match(line).group(0)
    # An unterminated string is left whole so that the literal parser rejects it.
    return line if line[len(code):].startswith('"') else code


def _expand(source: str):
    """Yield ``(original_line_no, text)`` with comments removed and ``repeat`` blocks unrolled."""
    lines = []
    for line_no, original in enumerate(source.splitlines(), start=1):
        line = _strip_comment(original).strip()
        if line:
            lines.append((line_no, line))
    emitted = 0
    work_units = 0
    in_graph = False

    def block_end(start: int, depth_line: int) -> int:
        nonlocal work_units
        depth = 0
        for k in range(start, len(lines)):
            work_units += 1  # Bound rescanning of a large empty block from an outer repeat.
            if work_units > MAX_REPEAT_WORK_UNITS:
                raise _error(depth_line, f"repeat expansion exceeds {MAX_REPEAT_WORK_UNITS} work units.")
            text = lines[k][1]
            if _REPEAT.match(text):
                depth += 1
            elif text == "}":
                if depth == 0:
                    return k
                depth -= 1
        raise _error(depth_line, "'repeat' block is missing its closing '}'.")

    def emit(lo: int, hi: int, env: dict[str, int], depth: int):
        nonlocal emitted, work_units, in_graph
        i = lo
        while i < hi:
            line_no, text = lines[i]
            match = _REPEAT.match(text)
            if match:
                work_units += 1  # Count visiting a repeat block, even when its range is empty.
                if work_units > MAX_REPEAT_WORK_UNITS:
                    raise _error(line_no, f"repeat expansion exceeds {MAX_REPEAT_WORK_UNITS} work units.")
                if not in_graph:
                    raise _error(line_no, "'repeat' is only allowed inside a graph.")
                if depth >= MAX_REPEAT_DEPTH:
                    raise _error(line_no, f"'repeat' nesting deeper than {MAX_REPEAT_DEPTH}.")
                var, a, b = match.group(1), int(match.group(2)), int(match.group(3))
                if var in env:
                    raise _error(line_no, f"repeat variable {var!r} shadows an outer one.")
                end = block_end(i + 1, line_no)
                if b - a > MAX_EXPANDED_LINES:
                    raise _error(line_no, "repeat range is too large.")
                for value in range(a, b):
                    work_units += 1
                    if work_units > MAX_REPEAT_WORK_UNITS:
                        raise _error(line_no, f"repeat expansion exceeds {MAX_REPEAT_WORK_UNITS} work units.")
                    yield from emit(i + 1, end, {**env, var: value}, depth + 1)
                i = end + 1
                continue
            if text == "}" and depth > 0:
                raise _error(line_no, "unexpected '}' in repeat body.")

            def sub(m):
                name, sign, off = m.groups()
                if name not in env:
                    raise _error(line_no, f"unknown repeat variable {name!r}.")
                return str(env[name] + (int(sign + off) if sign else 0))

            out = _SUBST.sub(sub, text) if depth else text
            if depth == 0:
                if _GRAPH.match(text):
                    in_graph = True
                elif text == "}":
                    in_graph = False
            emitted += 1
            if emitted > MAX_EXPANDED_LINES:
                raise _error(line_no, f"program expands to more than {MAX_EXPANDED_LINES} lines.")
            yield line_no, out
            i += 1

    yield from emit(0, len(lines), {}, 0)


def _refinement_checks(graph: dict[str, Any], refined: list[tuple[str, RefinementType]]) -> None:
    """Lower each refined input or result to plain nodes and a ``require`` contract."""
    for node_id, kind in refined:
        base = kind.base_type
        value = node_id + ".value"
        low, high, above, below, ok = (f"{node_id}__refine_{part}" for part in ("low", "high", "ge", "le", "ok"))

        def node(ident, op, inputs, output, attributes=None):
            graph["nodes"].append({"id": ident, "op": op, "version": 1, "inputs": inputs,
                                   "outputs": {"value": output}, "attributes": attributes or {}})

        node(low, "core.const", {}, base, {"value": kind.minimum})
        node(high, "core.const", {}, base, {"value": kind.maximum})
        node(above, f"core.{base}.ge", {"left": value, "right": low + ".value"}, "bool")
        node(below, f"core.{base}.le", {"left": value, "right": high + ".value"}, "bool")
        node(ok, "core.bool.and", {"left": above + ".value", "right": below + ".value"}, "bool")
        graph.setdefault("requires", []).append(ok)


def parse_text(source: str) -> dict[str, Any]:
    """Parse NOVA Text into a ``nova.graph/0.1`` module dict (not yet validated)."""
    if not isinstance(source, str):
        raise NovaError("NOVA Text source must be a string.")
    utf8_ok = _utf8_within_limit(source, MAX_TEXT_SOURCE_BYTES)
    if utf8_ok is None:
        raise NovaError("NOVA Text source must contain valid Unicode scalar values.")
    if not utf8_ok:
        raise NovaError(f"NOVA Text source exceeds {MAX_TEXT_SOURCE_BYTES} bytes.")
    line_breaks = sum(
        1 for _ in re.finditer(r"\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]", source)
    )
    trailing_break = bool(source) and source[-1] in "\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029"
    physical_lines = line_breaks + (0 if trailing_break else 1 if source else 0)
    if physical_lines > MAX_SOURCE_LINES:
        raise NovaError(f"NOVA Text source exceeds {MAX_SOURCE_LINES} physical lines.")
    module: dict[str, Any] = {"format": "nova.graph/0.1", "graphs": []}
    seen_module = False
    graph: dict[str, Any] | None = None
    types: dict[str, RefinementType] = {}
    refined: list[tuple[str, RefinementType]] = []

    for line_no, line in _expand(source):
        if graph is None:
            if line == "}":
                raise _error(line_no, "unexpected '}'.")
            match = _MODULE.match(line)
            if match:
                if seen_module or module["graphs"]:
                    raise _error(line_no, "'module' must appear once, before any graph.")
                module["module"] = match.group(1)
                seen_module = True
                continue
            match = _REFINEMENT.match(line)
            if match:
                name, base, low, high = match.groups()
                if module["graphs"]:
                    raise _error(line_no, "'type' must appear before the first graph.")
                if name in types or len(types) >= MAX_REFINEMENTS:
                    raise _error(line_no, f"duplicate or too many refined types: {name!r}.")
                try:
                    types[name] = RefinementType(name, base, int(low), int(high))
                except ValueError as exc:
                    raise _error(line_no, str(exc)) from None
                continue
            match = _GRAPH.match(line)
            if match:
                graph = {"name": match.group(1), "nodes": [], "outputs": {}}
                continue
            raise _error(line_no, f"expected 'module NAME' or 'graph NAME {{', got {line!r}.")

        if line == "}":
            _refinement_checks(graph, refined)
            refined = []
            module["graphs"].append(graph)
            graph = None
            continue
        match = _INPUT.match(line)
        if match:
            node_id, value_type = match.groups()
            if value_type in types:
                refined.append((node_id, types[value_type]))
                value_type = types[value_type].base_type
            graph["nodes"].append({"id": node_id, "op": "core.input", "version": 1, "inputs": {},
                                   "outputs": {"value": value_type}, "attributes": {}})
            continue
        match = _CAPABILITY.match(line)
        if match:
            cap_name, authority = match.groups()
            caps = graph.setdefault("capabilities", {})
            if cap_name in caps:
                raise _error(line_no, f"duplicate capability {cap_name!r}.")
            caps[cap_name] = authority
            continue
        if _ADJUSTED.match(line):
            if graph.get("adjusted_only"):
                raise _error(line_no, "duplicate adjusted_only.")
            graph["adjusted_only"] = True
            continue
        match = _CONTRACT.match(line)
        if match:
            kind, node_id = match.groups()
            key = "requires" if kind == "require" else "ensures"
            if node_id in graph.setdefault(key, []):
                raise _error(line_no, f"duplicate {kind} {node_id!r}.")
            graph[key].append(node_id)
            continue
        match = _OUT.match(line)
        if match:
            name, ref = match.groups()
            if name in graph["outputs"]:
                raise _error(line_no, f"duplicate output {name!r}.")
            graph["outputs"][name] = ref if "." in ref else ref + ".value"
            continue
        match = _CONST.match(line)
        if match:
            node_id, value_type, raw = match.groups()
            literal = _literal(raw, line_no)
            if value_type in types:  # a constant is checked now, before anything runs
                try:
                    check_value(types[value_type], literal, where=f"NOVA Text line {line_no}")
                except NovaError as exc:
                    raise _error(line_no, str(exc)) from None
                value_type = types[value_type].base_type
            graph["nodes"].append({
                "id": node_id, "op": "core.const", "version": 1, "inputs": {},
                "outputs": {"value": value_type}, "attributes": {"value": literal},
            })
            continue
        match = _NODE.match(line)
        if match:
            node_id, value_type, op, args, using = match.groups()
            attributes: dict[str, Any] = {}
            if op == "core.loop.fold":  # attributes are written @body: g, @max_iters: N, @result: s
                kept = []
                for part in args.split(","):
                    attr = re.match(r"^\s*@(body|max_iters|result)\s*:\s*(\S+)\s*$", part)
                    if attr:
                        key, raw = attr.groups()
                        if key in attributes:
                            raise _error(line_no, f"duplicate loop attribute '@{key}'.")
                        if key == "max_iters" and _INT.match(raw):
                            # No valid loop limit needs more digits than MAX_ITERS_LIMIT.
                            # Guard before int() so hostile decimal tokens never leak ValueError
                            # or trigger expensive conversion on runtimes with a higher digit cap.
                            if len(raw.lstrip("+-")) > len(str(MAX_ITERS_LIMIT)):
                                raise _error(line_no, f"'max_iters' exceeds the supported limit of {MAX_ITERS_LIMIT}.")
                            attributes[key] = int(raw)
                        else:
                            attributes[key] = raw
                    else:
                        kept.append(part)
                args = ",".join(kept)
            elif op == regions.IF_OP:  # attributes are written @then: graph, @else: graph
                kept = []
                for part in args.split(","):
                    attr = re.match(r"^\s*@(then|else)\s*:\s*(\S+)\s*$", part)
                    if attr:
                        key, raw = attr.groups()
                        if key in attributes:
                            raise _error(line_no, f"duplicate conditional attribute '@{key}'.")
                        attributes[key] = raw
                    else:
                        kept.append(part)
                args = ",".join(kept)
            if value_type in types:
                refined.append((node_id, types[value_type]))
                value_type = types[value_type].base_type
            node = {
                "id": node_id, "op": op, "version": 1, "inputs": _arguments(args, line_no),
                "outputs": {"value": value_type}, "attributes": attributes,
            }
            if using:
                node["capability"] = using
            graph["nodes"].append(node)
            continue
        raise _error(line_no, f"unrecognized statement {line!r}.")

    if graph is not None:
        raise NovaError("NOVA Text: unterminated graph block; missing '}'.")
    if not module["graphs"]:
        raise NovaError("NOVA Text: at least one graph is required.")
    return module
