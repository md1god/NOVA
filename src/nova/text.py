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
- ``input n: i32 in 1..12 as Month`` and ``n: i32 = const 5 in 1..12 as Month`` add a refinement (i32, i64, u64 only):
  the value must lie in the inclusive range. Only the reference interpreter supports it; other executors reject it.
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

_IDENT = r"[A-Za-z_][A-Za-z0-9_]*"
_TYPE = rf"{_IDENT}(?:\[\])?"  # e.g. i32, f64, f64[]
_QUALIFIED = rf"{_IDENT}(?:\.{_IDENT})*"
_MODULE = re.compile(rf"^module\s+({_IDENT})$")
_GRAPH = re.compile(rf"^graph\s+({_IDENT})\s*\{{$")
_ADJUSTED = re.compile(r"^adjusted_only$")
_CONTRACT = re.compile(rf"^(require|ensure)\s+({_IDENT}(?:\.{_IDENT})?)$")
_OUT = re.compile(rf"^out\s+({_IDENT})\s*=\s*({_IDENT}(?:\.{_IDENT})?)$")
_CONST = re.compile(rf"^({_IDENT})\s*:\s*({_TYPE})\s*=\s*const\s+(.+)$")
_NODE = re.compile(rf"^({_IDENT})\s*:\s*({_TYPE})\s*=\s*({_QUALIFIED})\s*\(([^()]*)\)(?:\s+using\s+({_IDENT}))?$")
_REFINE = rf"(?:\s+in\s+(-?[0-9]{{1,20}})\s*\.\.\s*(-?[0-9]{{1,20}})\s+as\s+({_IDENT}))?"
_INPUT = re.compile(rf"^input\s+({_IDENT})\s*:\s*({_TYPE}){_REFINE}$")
_CONST_REFINE = re.compile(rf"^(.+?){_REFINE}$")
_CAPABILITY = re.compile(rf"^capability\s+({_IDENT})\s*:\s*({_IDENT}\.{_IDENT})$")

_TEST = re.compile(r'^test\s+"([^"]+)"\s*\{$')
_TEST_GRAPH = re.compile(rf"^graph\s+({_IDENT})$")
_TEST_INPUT = re.compile(rf"^input\s+({_IDENT})\s*=\s*(.+)$")
_TEST_EXPECT = re.compile(rf"^expect\s+({_IDENT})\s*=\s*(.+)$")

_STRUCT = re.compile(rf"^struct\s+({_IDENT})\s*\{{\s*$")
_FIELD = re.compile(rf"^({_IDENT})\s*:\s*({_TYPE})$")
# Struct aliases represent existing scalar values only; array/tensor and arbitrary
# user-defined names are not first-class field types in this parser slice.
_STRUCT_SCALAR_TYPES = {"bool", "i32", "i64", "u64", "f64", "str", "bytes"}
_STRUCT_CTOR = re.compile(rf"^({_IDENT})\s*:\s*({_IDENT})\s*=\s*({_IDENT})\s*\(([^()]*)\)\s*$")

_ENUM = re.compile(rf"^enum\s+({_IDENT})\s*\{{\s*$")
_ENUM_VARIANT = re.compile(rf"^({_IDENT})\s*,?\s*$")
_MATCH = re.compile(rf"^({_IDENT})\s*:\s*({_TYPE})\s*=\s*match\s+({_IDENT}(?:\.{_IDENT})?)\s*\{{\s*$")
_MATCH_ARM = re.compile(rf"^({_IDENT})\s*=>\s*(.+)$")

_WHEN_FAIL = re.compile(rf"^when\s+({_IDENT}(?:\.{_IDENT})?)\s+fail\s+({_IDENT})\s*$")
_HANDLE = re.compile(rf"^({_IDENT})\s*:\s*({_TYPE})\s*=\s*({_IDENT})\s*\(([^()]*)\)\s+handle\s*\{{\s*$")
_HANDLE_ARM = re.compile(rf"^({_IDENT})\s*=>\s*(.+)$")

_FN = re.compile(rf"^fn\s+({_IDENT})\s*\(([^()]*)\)\s*->\s*({_TYPE})(?:\s+fails\s+({_IDENT}))?\s*{{\s*$")
_RETURN = re.compile(rf"^return\s+({_IDENT}(?:\.{_IDENT})?)$")
MAX_FN_PARAMS = 16
MAX_FN_BODY_NODES = 256
MAX_FN_INLINE_EXPANSIONS = 1024
MAX_FN_INLINE_DEPTH = 8
_INT = re.compile(r"^[+-]?(?:0|[1-9][0-9]*)$")
_FLOAT = re.compile(r"^[+-]?(?:[0-9]+\.[0-9]+|[0-9]+(?:\.[0-9]+)?[eE][+-]?[0-9]+)$")


_REPEAT = re.compile(r"^repeat\s+([A-Za-z_][A-Za-z0-9_]*)\s+in\s+(-?[0-9]{1,7})\s*\.\.\s*(-?[0-9]{1,7})\s*\{\s*$")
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


def _preflight_text_source(source: str) -> None:
    if not isinstance(source, str):
        raise NovaError("NOVA Text source must be a string.")
    if "??" in source:
        raise NovaError("NOVA Text: '??' silent-default operator is not allowed; use explicit handle/match.")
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


def _parse_fn_params(raw: str, line_no: int):
    params = []
    if not raw.strip():
        return params
    if raw.count(',') + 1 > MAX_FN_PARAMS:
        raise _error(line_no, f"fn has more than {MAX_FN_PARAMS} parameters.")
    for part in raw.split(','):
        m = re.match(rf"^\s*({_IDENT})\s*:\s*({_TYPE})\s*$", part)
        if not m:
            raise _error(line_no, f"invalid fn parameter {part.strip()!r}; expected name: type.")
        name, typ = m.groups()
        if any(p[0] == name for p in params):
            raise _error(line_no, f"duplicate fn parameter {name!r}.")
        params.append((name, typ))
    return params


def _check_fn(fn: dict[str, Any]) -> None:
    """Validate a ``fn`` body when it is declared, whether or not it is called.

    A body sees only its parameters and its own earlier values, never the
    caller's names, and the returned value has the declared type.
    """
    params = {name for name, _ in fn["params"]}
    local_types: dict[str, str] = {}
    returned = False
    for line_no, line in fn["body"]:
        if returned:
            raise _error(line_no, "statement after return.")
        if line.startswith("return "):
            ref = _RETURN.match(line).group(1)
            base, _, port = ref.partition(".")
            if base not in local_types or port not in ("", "value"):
                raise _error(line_no, f"fn {fn['name']!r} must return a value produced inside the fn body.")
            if local_types[base] != fn["return_type"]:
                raise _error(line_no, f"fn {fn['name']!r} declares {fn['return_type']} but returns {local_types[base]}.")
            returned = True
            continue
        mfail = _WHEN_FAIL.match(line)
        if mfail:
            if not fn.get('fails'):
                raise _error(line_no, f"'when ... fail ...' is only allowed inside a fn declared with fails.")
            cond = mfail.group(1)
            base, _, port = cond.partition('.')
            if port not in ('', 'value') or (base not in params and base not in local_types):
                raise _error(line_no, f"fail guard condition {cond!r} is not a known bool value.")
            cond_type = dict(fn["params"]).get(base, local_types.get(base))
            if cond_type != "bool":
                raise _error(line_no, f"fail guard condition {cond!r} must be bool, got {cond_type!r}.")
            continue
        const = _CONST.match(line)
        node = None if const else _NODE.match(line)
        if not const and not node:
            raise _error(line_no, f"unsupported statement inside fn {fn['name']!r}: {line!r}.")
        name, value_type = (const or node).group(1), (const or node).group(2)
        if name in params or name in local_types:
            raise _error(line_no, f"duplicate name {name!r} inside fn {fn['name']!r}.")
        if node:
            for ref in _arguments(node.group(4), line_no).values():
                base, _, port = ref.partition(".")
                if port != "value" or (base not in params and base not in local_types):
                    raise _error(line_no, f"fn {fn['name']!r} cannot use {ref!r}: it is not a parameter or local value.")
        local_types[name] = value_type


def _collect_tests(source: str) -> list[dict[str, Any]]:
    """Collect test blocks after source preflight; blocks must be module-level."""
    tests: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    cur: dict[str, Any] | None = None
    scope_depth = 0
    for line_no, original in enumerate(source.splitlines(), start=1):
        line = _strip_comment(original).strip()
        if not line:
            continue
        if cur is None:
            m = _TEST.match(line)
            if m:
                if scope_depth:
                    raise _error(line_no, "test blocks are only allowed at module scope.")
                name = m.group(1)
                if name in seen_names:
                    raise _error(line_no, f"duplicate test name {name!r}.")
                seen_names.add(name)
                cur = {"name": name, "graph": None, "inputs": {}, "expect": {}, "line": line_no}
                continue
            if line.endswith("{"):
                scope_depth += 1
            elif line == "}" and scope_depth:
                scope_depth -= 1
            continue
        if line == "}":
            if cur.get("graph") is None:
                raise _error(cur["line"], f"test {cur['name']!r} is missing 'graph NAME'.")
            if not cur.get("expect"):
                raise _error(cur["line"], f"test {cur['name']!r} is missing 'expect' assertions.")
            tests.append(cur)
            cur = None
            continue
        m = _TEST_GRAPH.match(line)
        if m:
            if cur["graph"] is not None:
                raise _error(line_no, "duplicate graph in test.")
            cur["graph"] = m.group(1)
            continue
        m = _TEST_INPUT.match(line)
        if m:
            name, raw = m.groups()
            if name in cur["inputs"]:
                raise _error(line_no, f"duplicate test input {name!r}.")
            cur["inputs"][name] = _literal(raw, line_no)
            continue
        m = _TEST_EXPECT.match(line)
        if m:
            name, raw = m.groups()
            if name in cur["expect"]:
                raise _error(line_no, f"duplicate expect {name!r}.")
            cur["expect"][name] = _literal(raw, line_no)
            continue
        raise _error(line_no, f"unrecognized test statement {line!r}.")
    if cur is not None:
        raise _error(cur["line"], f"unterminated test {cur['name']!r}.")
    return tests


def collect_tests(source: str) -> list[dict[str, Any]]:
    """Collect test blocks after applying the NOVA Text source/resource preflight."""
    _preflight_text_source(source)
    return _collect_tests(source)

def strip_test_blocks(source: str) -> str:
    """Preflight and remove valid module-level test blocks before graph parsing."""
    _preflight_text_source(source)
    _collect_tests(source)  # Reject malformed, misplaced, duplicate-name, or unterminated blocks.
    out = []
    in_test = False
    depth = 0
    for original in source.splitlines():
        line = _strip_comment(original).strip()
        if not in_test:
            if _TEST.match(line):
                in_test = True
                depth = 1
                out.append('')
                continue
            out.append(original)
        else:
            if line.endswith('{'):
                depth += 1
            if line == '}':
                depth -= 1
                if depth <= 0:
                    in_test = False
            out.append('')
    return '\n'.join(out) + ('\n' if source.endswith('\n') else '')


def _resolve_alias(ref: str, aliases: dict[str, str]) -> str:
    return aliases.get(ref, ref)


def _helper_ret_id(pass_inputs: dict[str, Any]) -> str:
    if "__ret" not in pass_inputs:
        return "__ret"
    suffix = len(pass_inputs)
    while "__ret_" + str(suffix) in pass_inputs:
        suffix += 1
    return "__ret_" + str(suffix)


def _helper_local_id(prefix: str, local: str, used: set[str]) -> str:
    base = f"{prefix}__{local}"
    candidate = base
    suffix = 2
    while candidate in used:
        candidate = f"{base}_{suffix}"
        suffix += 1
    used.add(candidate)
    return candidate

def parse_text(source: str) -> dict[str, Any]:
    """Parse NOVA Text into a ``nova.graph/0.1`` module dict (not yet validated)."""
    source = strip_test_blocks(source)
    module: dict[str, Any] = {"format": "nova.graph/0.1", "graphs": []}
    seen_module = False
    graph: dict[str, Any] | None = None

    functions: dict[str, dict[str, Any]] = {}
    fn_current: dict[str, Any] | None = None
    inline_budget = [0]
    structs: dict[str, dict[str, str]] = {}
    struct_current: dict[str, Any] | None = None
    aliases: dict[str, str] = {}  # name.field -> node_ref
    alias_bases: set[str] = set()
    seen_ids: set[str] = set()
    tracked_nodes = 0
    enums: dict[str, list[str]] = {}  # name -> [variants]
    enum_current: dict[str, Any] | None = None
    match_current: dict[str, Any] | None = None
    handle_current: dict[str, Any] | None = None
    pending_helper_graphs: list[dict[str, Any]] = []

    def _inline_fn(line_no: int, node_id: str, value_type: str, op: str, args_raw: str, using: str | None, depth: int):
        if using:
            raise _error(line_no, f"function call {op!r} cannot use a capability binding.")
        if op not in functions:
            return None
        if depth > MAX_FN_INLINE_DEPTH:
            raise _error(line_no, f"fn inline depth exceeds {MAX_FN_INLINE_DEPTH}.")
        inline_budget[0] += 1
        if inline_budget[0] > MAX_FN_INLINE_EXPANSIONS:
            raise _error(line_no, f"fn inline expansion count exceeds {MAX_FN_INLINE_EXPANSIONS}.")
        fn = functions[op]
        if fn.get('fails'):
            raise _error(line_no, f"call to failable fn {op!r} must be handled explicitly (handle/match); implicit propagation and '??' are not allowed.")
        if value_type != fn["return_type"]:
            raise _error(line_no, f"fn {op!r} returns {fn['return_type']}, not {value_type}.")
        call_args = {
            name: _resolve_alias(ref, aliases)
            for name, ref in _arguments(args_raw, line_no).items()
        }
        expected = [p[0] for p in fn["params"]]
        if set(call_args.keys()) != set(expected):
            raise _error(line_no, f"fn {op!r} expects arguments {expected!r}.")
        param_map = {name: call_args[name] for name in expected}
        defined = {n["id"]: n["outputs"] for n in graph["nodes"]}
        for name, type_name in fn["params"]:
            base, _, port = param_map[name].partition(".")
            if defined.get(base, {}).get(port) != type_name:
                raise _error(line_no, f"fn {op!r} argument {name!r} must be an earlier {type_name} value.")
        renames: dict[str, str] = {}
        used_ids = {n["id"] for n in graph["nodes"]}
        used_ids.add(node_id)
        ret_ref = None
        for body_line_no, bline in fn["body"]:
            if bline.startswith('return '):
                rm = _RETURN.match(bline)
                if not rm:
                    raise _error(body_line_no, f"invalid return statement {bline!r}.")
                ret_ref = rm.group(1)
                continue
            m_const = _CONST.match(bline)
            m_node = _NODE.match(bline)
            if m_const:
                nid = m_const.group(1)
            elif m_node:
                nid = m_node.group(1)
            else:
                raise _error(body_line_no, f"unsupported statement inside fn {op!r}: {bline!r}.")
            renames[nid] = _helper_local_id(node_id, nid, used_ids)
        if ret_ref is None:
            raise _error(fn["line_no"], f"fn {op!r} is missing return.")
        def _map_ref(ref: str) -> str:
            base, outp = (ref.split('.', 1) + ['value'])[:2] if '.' in ref else (ref, 'value')
            if base in param_map:
                pref = param_map[base]
                return pref if '.' in pref else pref + '.value'
            if base in renames:
                return renames[base] + '.' + outp
            return base + '.' + outp
        out_nodes = []
        for body_line_no, bline in fn["body"]:
            if bline.startswith('return '):
                continue
            m_const = _CONST.match(bline)
            if m_const:
                nid, vtype, raw = m_const.groups()
                out_nodes.append({
                    "id": renames[nid], "op": "core.const", "version": 1, "inputs": {},
                    "outputs": {"value": vtype}, "attributes": {"value": _literal(raw, body_line_no)},
                })
                continue
            m_node = _NODE.match(bline)
            if m_node:
                nid, vtype, bop, bargs, busing = m_node.groups()
                binputs = _arguments(bargs, body_line_no)
                mapped = {k: _map_ref(v) for k, v in binputs.items()}
                node = {"id": renames[nid], "op": bop, "version": 1, "inputs": mapped,
                        "outputs": {"value": vtype}, "attributes": {}}
                if busing:
                    node["capability"] = busing
                out_nodes.append(node)
                continue
        rbase, rout = (ret_ref.split('.',1) + ['value'])[:2] if '.' in ret_ref else (ret_ref, 'value')
        if rbase in param_map:
            final_ref = param_map[rbase] if '.' in param_map[rbase] else param_map[rbase] + '.value'
        elif rbase in renames:
            final_ref = renames[rbase] + '.' + rout
        else:
            final_ref = rbase + '.' + rout
        final_base = final_ref.split('.')[0]
        replaced = False
        for n in out_nodes:
            if n['id'] == final_base:
                n['id'] = node_id
                replaced = True
                break
        if not replaced:
            raise _error(line_no, f"fn {op!r} must return a value produced inside the fn body (not a direct parameter).")
        for n in out_nodes:
            for k,v in list(n.get('inputs',{}).items()):
                if v.startswith(final_base + '.'):
                    n['inputs'][k] = node_id + '.' + v.split('.',1)[1]
        return out_nodes, node_id + '.' + (final_ref.split('.',1)[1] if '.' in final_ref else 'value')


    def _lower_handled_call(hc: dict[str, Any]) -> None:
        op = hc['op']
        if op not in functions:
            raise _error(hc['line_no'], f"unknown failable function {op!r}.")
        fn = functions[op]
        if not fn.get('fails'):
            raise _error(hc['line_no'], f"function {op!r} is not declared with fails.")
        err_enum = fn['fails']
        if err_enum not in enums:
            raise _error(hc['line_no'], f"unknown error enum {err_enum!r}.")
        variants = enums[err_enum]
        # parse arms
        seen = [v for v,_ in hc['arms']]
        if len(seen) != len(set(seen)):
            raise _error(hc['line_no'], "duplicate handle arm.")
        extra = [v for v in seen if v not in variants]
        if extra:
            raise _error(hc['line_no'], f"unknown handle arm(s): {extra!r}.")
        # find guard in fn body
        guard = None
        prelude = []
        postlude = []
        saw_guard = False
        ret_ref = None
        for body_line_no, bline in fn['body']:
            if bline.startswith('return '):
                rm = _RETURN.match(bline)
                if not rm:
                    raise _error(body_line_no, f"invalid return statement {bline!r}.")
                ret_ref = rm.group(1)
                continue
            m = _WHEN_FAIL.match(bline)
            if m:
                if saw_guard:
                    raise _error(body_line_no, "v1 supports at most one 'when ... fail ...' guard in a fails fn.")
                guard = {'cond': m.group(1), 'variant': m.group(2), 'line_no': body_line_no}
                saw_guard = True
                continue
            if not saw_guard:
                prelude.append((body_line_no, bline))
            else:
                postlude.append((body_line_no, bline))
        if guard is None:
            raise _error(hc['line_no'], f"fails fn {op!r} has no 'when <cond> fail <Variant>' guard; v1 explicit-error lowering requires one.")
        if guard['variant'] not in variants:
            raise _error(guard['line_no'], f"unknown error variant {guard['variant']!r} for enum {err_enum!r}.")
        reachable = [guard['variant']]
        missing = [v for v in reachable if v not in seen]
        never_run = [v for v in seen if v not in reachable]
        if never_run:
            raise _error(hc['line_no'], f"handle arm(s) can never run for this call: {never_run!r}.")
        if missing:
            raise _error(hc['line_no'], f"non-exhaustive handle: missing {missing!r}.")
        if ret_ref is None:
            raise _error(fn['line_no'], f"fn {op!r} is missing return.")
        # map args
        call_args = _arguments(hc['args_raw'], hc['line_no'])
        expected = [pname for pname,_ in fn['params']]
        if set(call_args.keys()) != set(expected):
            raise _error(hc['line_no'], f"fn {op!r} expects arguments {expected!r}.")
        if hc['type'] != fn['return_type']:
            raise _error(hc['line_no'], f"fn {op!r} returns {fn['return_type']}, not {hc['type']}.")
        param_map = {name: call_args[name] for name in expected}
        defined = {n['id']: n.get('outputs', {}) for n in graph['nodes']}
        for inp_name, inp_def in (graph.get('inputs') or {}).items():
            # inputs are also nodes in graph; defined already has them
            pass
        for name, type_name in fn['params']:
            ref = _resolve_alias(param_map[name], aliases)
            base, _, port = ref.partition('.')
            port = port or 'value'
            if defined.get(base, {}).get(port) != type_name:
                raise _error(hc['line_no'], f"fn {op!r} argument {name!r} must be an earlier {type_name} value.")
            param_map[name] = ref
        node_id = hc['name']
        # rename prelude nodes into main graph
        renames = {}
        used_ids = {n["id"] for n in graph["nodes"]}
        used_ids.add(node_id)
        for body_line_no, bline in prelude:
            m_const = _CONST.match(bline)
            m_node = _NODE.match(bline)
            if m_const:
                nid = m_const.group(1)
            elif m_node:
                nid = m_node.group(1)
            else:
                raise _error(body_line_no, f"unsupported statement inside fails fn {op!r}: {bline!r}.")
            renames[nid] = _helper_local_id(node_id, nid, used_ids)
        def _map_ref(ref: str) -> str:
            base, outp = (ref.split('.', 1) + ['value'])[:2] if '.' in ref else (ref, 'value')
            if base in param_map:
                pref = param_map[base]
                return pref if '.' in pref else pref + '.value'
            if base in renames:
                return renames[base] + '.' + outp
            return base + '.' + outp
        # emit prelude into main graph
        for body_line_no, bline in prelude:
            m_const = _CONST.match(bline)
            if m_const:
                nid, vtype, raw = m_const.groups()
                graph['nodes'].append({"id": renames[nid], "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": vtype}, "attributes": {"value": _literal(raw, body_line_no)}})
                continue
            m_node = _NODE.match(bline)
            if m_node:
                nid, vtype, bop, bargs, busing = m_node.groups()
                binputs = {k: _map_ref(v) for k,v in _arguments(bargs, body_line_no).items()}
                node = {"id": renames[nid], "op": bop, "version": 1, "inputs": binputs, "outputs": {"value": vtype}, "attributes": {}}
                if busing:
                    node["capability"] = busing
                graph['nodes'].append(node)
        # condition ref
        cond_ref = _map_ref(guard['cond'])
        # build pass-through inputs for region graphs (all known nodes/inputs)
        node_types = {}
        for n2 in graph['nodes']:
            for _outname, outtype in n2.get('outputs', {}).items():
                node_types[n2['id']] = outtype
        for inp_name, inp_def in (graph.get('inputs') or {}).items():
            node_types[inp_name] = inp_def.get('type', hc['type']) if isinstance(inp_def, dict) else hc['type']
        ref_bases = set()
        # collect refs from postlude and return and handler exprs
        def collect_from_line(bline):
            for tok in re.findall(r"[A-Za-z_][A-Za-z0-9_.]*", bline):
                if tok.startswith('core.') or tok in ('true','false','when','fail','return'): continue
                base = tok.split('.')[0]
                if any(n2['id']==base for n2 in graph['nodes']) or base in (graph.get('inputs') or {}) or base in renames or base in param_map:
                    ref_bases.add(_map_ref(base).split('.')[0] if base in renames or base in param_map else base)
        for _, bline in postlude:
            collect_from_line(bline)
        collect_from_line(ret_ref)
        for _, expr in hc['arms']:
            for tok in re.findall(r"[A-Za-z_][A-Za-z0-9_.]*", expr):
                if tok.startswith('core.') or tok in ('true','false'): continue
                base = tok.split('.')[0]
                if any(n2['id']==base for n2 in graph['nodes']) or base in (graph.get('inputs') or {}):
                    ref_bases.add(base)
        for inp_name in (graph.get('inputs') or {}).keys():
            ref_bases.add(inp_name)
        # also include all prelude-produced nodes (they're in main graph) that postlude might need? postlude refs are mapped
        # ensure condition base
        ref_bases.add(cond_ref.split('.')[0])
        pass_inputs = {}
        pass_args = {}
        for rb in sorted(ref_bases):
            if any(n2['id']==rb for n2 in graph['nodes']) or rb in (graph.get('inputs') or {}):
                pass_inputs[rb] = {"type": node_types.get(rb, hc['type'])}
                pass_args[rb] = rb + '.value'
        def _input_nodes():
            return [{"id": rb, "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": spec["type"]}, "attributes": {}} for rb, spec in pass_inputs.items()]

        # build ok region (postlude + return)
        prefix = f"__handle{len(module.get('graphs', [])) + len(pending_helper_graphs)}_{node_id}"
        ok_gname = f"{prefix}_ok"
        ok_nodes = list(_input_nodes())
        # rename postlude nodes within ok region
        ok_renames = {}
        for body_line_no, bline in postlude:
            m_const = _CONST.match(bline); m_node = _NODE.match(bline)
            if m_const: nid = m_const.group(1)
            elif m_node: nid = m_node.group(1)
            else: raise _error(body_line_no, f"unsupported statement inside fails fn {op!r}: {bline!r}.")
            ok_renames[nid] = f"{nid}"
        def _map_ok(ref: str) -> str:
            base, outp = (ref.split('.',1)+['value'])[:2] if '.' in ref else (ref,'value')
            if base in param_map:
                pref = param_map[base]
                mapped = pref if '.' in pref else pref + '.value'
                # map to outer graph ref, but inside ok graph we need input names
                mb = mapped.split('.')[0]
                return mb + '.' + (mapped.split('.')[1] if '.' in mapped else 'value')
            if base in renames:
                # refers to prelude node which is in main graph; passed as input
                mapped = renames[base] + '.' + outp
                mb = mapped.split('.')[0]
                return mb + '.' + (mapped.split('.')[1] if '.' in mapped else 'value')
            if base in ok_renames:
                return ok_renames[base] + '.' + outp
            # maybe an outer node passed as input
            return base + '.' + outp
        for body_line_no, bline in postlude:
            m_const = _CONST.match(bline)
            if m_const:
                nid, vtype, raw = m_const.groups()
                ok_nodes.append({"id": nid, "op":"core.const","version":1,"inputs":{},"outputs":{"value":vtype},"attributes":{"value":_literal(raw, body_line_no)}})
                continue
            m_node = _NODE.match(bline)
            if m_node:
                nid, vtype, bop, bargs, busing = m_node.groups()
                binputs = {k:_map_ok(v) for k,v in _arguments(bargs, body_line_no).items()}
                node = {"id":nid,"op":bop,"version":1,"inputs":binputs,"outputs":{"value":vtype},"attributes":{}}
                if busing: node["capability"] = busing
                ok_nodes.append(node)
        # ok return
        ok_ret = _map_ok(ret_ref)
        pending_helper_graphs.append({"name": ok_gname, "nodes": ok_nodes, "outputs": {"value": ok_ret}})

        # build err region for the guard variant (handler)
        # find handler for guard variant
        handler_expr = None
        for v, expr in hc['arms']:
            if v == guard['variant']:
                handler_expr = expr.strip()
                break
        if handler_expr is None:
            raise _error(hc['line_no'], f"missing handler for error variant {guard['variant']!r}.")
        err_gname = f"{prefix}_err"
        err_nodes = list(_input_nodes())
        # handler expr can be literal or ref or op call
        ret_id = _helper_ret_id(pass_inputs)
        try:
            lit = _literal(handler_expr, hc['line_no'])
            err_nodes.append({"id":ret_id,"op":"core.const","version":1,"inputs":{},"outputs":{"value":hc['type']},"attributes":{"value":lit}})
            err_ret = ret_id + ".value"
        except Exception:
            m = re.match(rf"^({_QUALIFIED})\s*\(([^()]*)\)\s*$", handler_expr)
            if m:
                hop2, hargs2 = m.groups()
                op_inputs = {}
                for k,v in _arguments(hargs2, hc['line_no']).items():
                    v = _resolve_alias(v, aliases)
                    op_inputs[k] = v if '.' in v else v + '.value'
                err_nodes.append({"id":ret_id,"op":hop2,"version":1,"inputs":op_inputs,"outputs":{"value":hc['type']},"attributes":{}})
                err_ret = ret_id + ".value"
            else:
                rref = _resolve_alias(handler_expr, aliases)
                if '.' not in rref: rref = rref + '.value'
                err_ret = rref
        pending_helper_graphs.append({"name": err_gname, "nodes": err_nodes, "outputs": {"value": err_ret}})

        # emit region.if in main graph
        graph['nodes'].append({"id": node_id, "op":"core.region.if","version":1,
            "inputs":{"condition": cond_ref, **pass_args},
            "outputs":{"value": hc['type']},
            "attributes":{"then": err_gname, "else": ok_gname}})

    def _lower_match(mc: dict[str, Any]) -> None:
        scrut = _resolve_alias(mc['scrutinee'], aliases)
        scrut_base = scrut.split('.')[0]
        # scrutinee must be a known i32-typed value (graph input or declared node)
        node_types_known: dict[str, str] = {}
        for n2 in graph['nodes']:
            for _outname, outtype in n2.get('outputs', {}).items():
                node_types_known[n2['id']] = outtype
        for inp_name, inp_def in (graph.get('inputs') or {}).items():
            node_types_known[inp_name] = inp_def.get('type') if isinstance(inp_def, dict) else inp_def
        scrut_type = node_types_known.get(scrut_base)
        if scrut_type is None:
            raise _error(mc['line_no'], f"unknown match scrutinee {mc['scrutinee']!r}.")
        if scrut_type != 'i32':
            raise _error(mc['line_no'], f"match scrutinee must be an i32 enum tag, got {scrut_type!r}.")
        scrut_ref = scrut if '.' in scrut else scrut + '.value'
        arm_names = {variant for variant, _expr in mc['arms']}
        for variant, _expr in mc['arms']:
            if not any(variant in variants for variants in enums.values()):
                raise _error(mc['line_no'], f"unknown enum variant {variant!r} in match.")
        # Variant names may be shared between enums: prefer the enum covered exactly.
        candidates = [en for en, variants in enums.items() if arm_names <= set(variants)]
        exact = [en for en in candidates if arm_names == set(enums[en])]
        if not candidates:
            raise _error(mc['line_no'], "match arms mix variants from different enums.")
        if len(exact) > 1 or (not exact and len(candidates) > 1):
            raise _error(mc['line_no'], f"ambiguous match: arms fit several enums {exact or candidates!r}.")
        enum_name = (exact or candidates)[0]
        variants = enums[enum_name]
        seen = [v for v, _ in mc['arms']]
        if len(seen) != len(set(seen)):
            raise _error(mc['line_no'], "duplicate match arm.")
        missing = [v for v in variants if v not in seen]
        extra = [v for v in seen if v not in variants]
        if extra:
            raise _error(mc['line_no'], f"unknown match arm(s): {extra!r}.")
        if missing:
            raise _error(mc['line_no'], f"non-exhaustive match: missing {missing!r}.")
        ordered = [(v, expr) for v in variants for (vv, expr) in mc['arms'] if vv == v]

        node_types: dict[str, str] = {}
        for n2 in graph['nodes']:
            for _outname, outtype in n2.get('outputs', {}).items():
                node_types[n2['id']] = outtype
        for inp_name, inp_def in (graph.get('inputs') or {}).items():
            node_types[inp_name] = inp_def.get('type', mc['type']) if isinstance(inp_def, dict) else mc['type']
        ref_bases: set[str] = set()
        scr_base = scrut_ref.split('.')[0]
        if scr_base in node_types or any(n2['id'] == scr_base for n2 in graph['nodes']) or scr_base in (graph.get('inputs') or {}):
            ref_bases.add(scr_base)
        for _v, expr in ordered:
            for tok in re.findall(r"[A-Za-z_][A-Za-z0-9_.]*", expr):
                if tok.startswith('core.') or tok in ('true', 'false'):
                    continue
                base = tok.split('.')[0]
                if any(n2['id'] == base for n2 in graph['nodes']) or base in (graph.get('inputs') or {}):
                    ref_bases.add(base)
        for inp_name in (graph.get('inputs') or {}).keys():
            ref_bases.add(inp_name)
        pass_inputs = {rb: {"type": node_types.get(rb, mc['type'])} for rb in sorted(ref_bases)
                       if (any(n2['id'] == rb for n2 in graph['nodes']) or rb in (graph.get('inputs') or {}))}
        pass_args = {rb: rb + '.value' for rb in pass_inputs.keys()}
        def _input_nodes():
            return [{"id": rb, "op": "core.input", "version": 1, "inputs": {}, "outputs": {"value": spec["type"]}, "attributes": {}} for rb, spec in pass_inputs.items()]

        prefix = f"__match{len(module.get('graphs', []))}_{mc['name']}"

        def make_arm_graph(arm_name: str, expr: str, line_no: int) -> str:
            gname = f"{prefix}_{arm_name}"
            expr_s = expr.strip()
            try:
                lit = _literal(expr_s, line_no)
                ret_id = _helper_ret_id(pass_inputs)
                g = {"name": gname, "nodes": _input_nodes() + [
                    {"id": ret_id, "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": mc['type']}, "attributes": {"value": lit}}
                ], "outputs": {"value": ret_id + ".value"}}
                pending_helper_graphs.append(g)
                return gname
            except Exception:
                pass
            m = re.match(rf"^({_QUALIFIED})\s*\(([^()]*)\)\s*$", expr_s)
            if m:
                op, args_raw = m.groups()
                op_inputs = {}
                for k, v in _arguments(args_raw, line_no).items():
                    v = _resolve_alias(v, aliases)
                    op_inputs[k] = v if '.' in v else v + '.value'
                ret_id = _helper_ret_id(pass_inputs)
                g = {"name": gname, "nodes": _input_nodes() + [
                    {"id": ret_id, "op": op, "version": 1, "inputs": op_inputs, "outputs": {"value": mc['type']}, "attributes": {}}
                ], "outputs": {"value": ret_id + ".value"}}
                pending_helper_graphs.append(g)
                return gname
            rref = _resolve_alias(expr_s, aliases)
            if '.' not in rref:
                rref = rref + '.value'
            g = {"name": gname, "nodes": _input_nodes(), "outputs": {"value": rref}}
            pending_helper_graphs.append(g)
            return gname

        arm_graphs = {v: make_arm_graph(v, expr, mc['line_no']) for v, expr in ordered}
        n = len(ordered)
        for i in range(n - 1, -1, -1):
            v, _expr = ordered[i]
            tag = variants.index(v)
            then_g = arm_graphs[v]
            else_g = arm_graphs[ordered[n - 1][0]] if i == n - 1 else f"{prefix}_decide_{i+1}_{ordered[i+1][0]}"
            tag_id = f"__match_{mc['name']}_tag_{v}"
            eq_id = f"__match_{mc['name']}_eq_{v}"
            if i == 0:
                graph['nodes'].append({"id": tag_id, "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": tag}})
                graph['nodes'].append({"id": eq_id, "op": "core.i32.eq", "version": 1,
                    "inputs": {"left": scrut_ref, "right": f"{tag_id}.value"}, "outputs": {"value": "bool"}, "attributes": {}})
                # Reject tags outside the enum before any arm can run: the last
                # arm is otherwise reached by every unmatched value.
                guard = f"__match_{mc['name']}_valid"
                any_ref = f"{eq_id}.value"
                for other in variants[1:]:
                    k = variants.index(other)
                    graph['nodes'].append({"id": f"{guard}_c{k}", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": k}})
                    graph['nodes'].append({"id": f"{guard}_e{k}", "op": "core.i32.eq", "version": 1,
                        "inputs": {"left": scrut_ref, "right": f"{guard}_c{k}.value"}, "outputs": {"value": "bool"}, "attributes": {}})
                    graph['nodes'].append({"id": f"{guard}_o{k}", "op": "core.bool.or", "version": 1,
                        "inputs": {"left": any_ref, "right": f"{guard}_e{k}.value"}, "outputs": {"value": "bool"}, "attributes": {}})
                    any_ref = f"{guard}_o{k}.value"
                graph['nodes'].append({"id": guard, "op": "core.bool.assert", "version": 1,
                    "inputs": {"condition": any_ref}, "outputs": {"value": "bool"}, "attributes": {}})
                graph['nodes'].append({"id": f"{guard}_gate", "op": "core.bool.and", "version": 1,
                    "inputs": {"left": f"{eq_id}.value", "right": f"{guard}.value"}, "outputs": {"value": "bool"}, "attributes": {}})
                graph['nodes'].append({"id": mc['name'], "op": "core.region.if", "version": 1,
                    "inputs": {"condition": f"{guard}_gate.value", **pass_args},
                    "outputs": {"value": mc['type']}, "attributes": {"then": then_g, "else": else_g}})
            else:
                gname = f"{prefix}_decide_{i}_{v}"
                ret_id = _helper_ret_id(pass_inputs)
                nodes = [
                    {"id": tag_id, "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": tag}},
                    {"id": eq_id, "op": "core.i32.eq", "version": 1,
                     "inputs": {"left": scrut_ref, "right": f"{tag_id}.value"}, "outputs": {"value": "bool"}, "attributes": {}},
                    {"id": ret_id, "op": "core.region.if", "version": 1,
                     "inputs": {"condition": f"{eq_id}.value", **pass_args},
                     "outputs": {"value": mc['type']}, "attributes": {"then": then_g, "else": else_g}},
                ]
                pending_helper_graphs.append({"name": gname, "nodes": _input_nodes() + nodes, "outputs": {"value": ret_id + ".value"}})

    def _duplicate_name(node_id: str) -> bool:
        return node_id in seen_ids or node_id in alias_bases

    for line_no, line in _expand(source):
        if graph is not None and len(graph["nodes"]) != tracked_nodes:
            for node in graph["nodes"][tracked_nodes:]:
                nid = node.get("id")
                if type(nid) is str:
                    seen_ids.add(nid)
            tracked_nodes = len(graph["nodes"])
        if enum_current is not None:
            if line == '}':
                if not enum_current['variants']:
                    raise _error(line_no, f"enum {enum_current['name']!r} must declare at least one variant.")
                enums[enum_current['name']] = list(enum_current['variants'])
                enum_current = None
                continue
            mvar = _ENUM_VARIANT.match(line)
            if not mvar:
                raise _error(line_no, f"invalid enum variant {line!r}.")
            vname = mvar.group(1)
            if vname in enum_current['variants']:
                raise _error(line_no, f"duplicate enum variant {vname!r}.")
            enum_current['variants'].append(vname)
            continue
        if match_current is not None:
            if line == '}':
                if not match_current['arms']:
                    raise _error(match_current['line_no'], "match requires at least one arm.")
                _lower_match(match_current)
                match_current = None
                continue
            marm = _MATCH_ARM.match(line)
            if not marm:
                raise _error(line_no, f"invalid match arm {line!r}; expected Variant => expr.")
            arm_variant, expr = marm.groups()
            match_current['arms'].append((arm_variant, expr.strip()))
            continue
        if handle_current is not None:
            if line == '}':
                if not handle_current['arms']:
                    raise _error(handle_current['line_no'], "handle requires at least one arm.")
                _lower_handled_call(handle_current)
                handle_current = None
                continue
            marm = _HANDLE_ARM.match(line)
            if not marm:
                raise _error(line_no, f"invalid handle arm {line!r}; expected Variant => expr.")
            arm_variant, expr = marm.groups()
            handle_current['arms'].append((arm_variant, expr.strip()))
            continue
        if struct_current is not None:
            if line == '}':
                if not struct_current['fields']:
                    raise _error(line_no, f"struct {struct_current['name']!r} must declare at least one field.")
                structs[struct_current['name']] = dict(struct_current['fields'])
                struct_current = None
                continue
            mfield = _FIELD.match(line)
            if not mfield:
                raise _error(line_no, f"invalid struct field {line!r}; expected name: type.")
            fname, ftype = mfield.groups()
            if ftype not in _STRUCT_SCALAR_TYPES:
                raise _error(line_no, f"struct field type {ftype!r} is not a supported scalar type.")
            if fname in struct_current['fields']:
                raise _error(line_no, f"duplicate field {fname!r} in struct {struct_current['name']!r}.")
            if len(struct_current['fields']) >= 64:
                raise _error(line_no, "struct has too many fields (max 64).")
            struct_current['fields'][fname] = ftype
            continue
        if fn_current is not None:
            if line == '}':
                if fn_current.get('return_ref') is None:
                    raise _error(line_no, f"fn {fn_current['name']!r} is missing return.")
                _check_fn(fn_current)
                if fn_current['name'] in enums or fn_current['name'] in structs:
                    raise _error(line_no, f"duplicate type/fn name {fn_current['name']!r}.")
                if fn_current.get('fails') and fn_current['fails'] not in enums:
                    raise _error(line_no, f"fn {fn_current['name']!r} declares fails {fn_current['fails']!r} but no such enum exists.")
                functions[fn_current['name']] = fn_current
                fn_current = None
                continue
            if line.startswith('return '):
                if fn_current.get('return_ref') is not None:
                    raise _error(line_no, 'duplicate return.')
                mret = _RETURN.match(line)
                if not mret:
                    raise _error(line_no, f"invalid return statement {line!r}.")
                fn_current['return_ref'] = mret.group(1)
                fn_current['body'].append((line_no, line))
                continue
            if len(fn_current['body']) >= MAX_FN_BODY_NODES:
                raise _error(line_no, f"fn body exceeds {MAX_FN_BODY_NODES} nodes.")
            fn_current['body'].append((line_no, line))
            continue
        if graph is None:
            if line == "}":
                raise _error(line_no, "unexpected '}'.")
            match = _MODULE.match(line)
            if match:
                if seen_module or module["graphs"] or functions:
                    raise _error(line_no, "'module' must appear once, before any graph or fn.")
                module["module"] = match.group(1)
                seen_module = True
                continue
            match = _ENUM.match(line)
            if match:
                ename = match.group(1)
                if ename in enums or ename in structs or ename in functions:
                    raise _error(line_no, f"duplicate type/fn name {ename!r}.")
                enum_current = {"name": ename, "variants": []}
                continue
            match = _STRUCT.match(line)
            if match:
                sname = match.group(1)
                if sname in structs or sname in functions or sname in enums:
                    raise _error(line_no, f"duplicate type/fn name {sname!r}.")
                struct_current = {"name": sname, "fields": {}, "line_no": line_no}
                continue
            match = _FN.match(line)
            if match:
                fname, params_raw, ret_type = match.group(1), match.group(2), match.group(3)
                fails_name = match.group(4)
                if fname in functions or fname in structs:
                    raise _error(line_no, f"duplicate type/fn name {fname!r}.")
                params = _parse_fn_params(params_raw, line_no)
                fn_current = {"name": fname, "params": params, "return_type": ret_type, "fails": fails_name, "body": [], "line_no": line_no, "return_ref": None}
                continue
            match = _GRAPH.match(line)
            if match:
                aliases.clear()  # Struct aliases are scoped to their graph.
                alias_bases.clear()
                seen_ids.clear()
                tracked_nodes = 0
                graph = {"name": match.group(1), "nodes": [], "outputs": {}}
                continue
            raise _error(line_no, f"expected 'module NAME', 'fn NAME(...) -> TYPE {{', or 'graph NAME {{', got {line!r}.")

        if line == "}":
            post_ids: set[str] = set()
            for node in graph["nodes"]:
                nid = node.get("id")
                if type(nid) is str:
                    if nid in post_ids:
                        raise _error(line_no, f"duplicate graph value name {nid!r} (duplicate node id).")
                    post_ids.add(nid)
            module["graphs"].append(graph)
            if pending_helper_graphs:
                for hg in pending_helper_graphs:
                    seen_h: set[str] = set()
                    for node in hg.get("nodes", []):
                        nid = node.get("id")
                        if type(nid) is str:
                            if nid in seen_h:
                                raise _error(line_no, f"duplicate graph value name {nid!r} (duplicate node id).")
                            seen_h.add(nid)
                module["graphs"].extend(pending_helper_graphs)
                pending_helper_graphs.clear()
            graph = None
            continue
        match = _INPUT.match(line)
        if match:
            node_id, value_type, low, high, refined_name = match.groups()
            if _duplicate_name(node_id):
                raise _error(line_no, f"duplicate graph value name {node_id!r} (duplicate node id).")
            attributes = {} if refined_name is None else {
                "refinement": {"name": refined_name, "min": int(low), "max": int(high)}}
            graph["nodes"].append({"id": node_id, "op": "core.input", "version": 1, "inputs": {},
                                   "outputs": {"value": value_type}, "attributes": attributes})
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
            kind, ref = match.groups()
            resolved = _resolve_alias(ref, aliases)
            node_id, separator, output_name = resolved.partition(".")
            if separator and output_name != "value":
                raise _error(line_no, f"{kind} requires a scalar value reference, got {resolved!r}.")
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
            resolved = _resolve_alias(ref, aliases)
            graph["outputs"][name] = resolved if "." in resolved else resolved + ".value"
            continue
        m_ev = re.match(rf"^({_IDENT})\s*:\s*({_TYPE})\s*=\s*({_IDENT}\.{_IDENT})\s*$", line)
        if m_ev:
            nid, vtype, ref = m_ev.groups()
            if '.' in ref:
                ename, vname = ref.split('.', 1)
                if ename in enums:
                    if vname not in enums[ename]:
                        raise _error(line_no, f"unknown variant {vname!r} in enum {ename!r}.")
                    if vtype != "i32":
                        raise _error(line_no, f"enum variant {ename}.{vname} must be assigned to i32, got {vtype!r}.")
                    if _duplicate_name(nid):
                        raise _error(line_no, f"duplicate graph value name {nid!r} (duplicate node id).")
                    tag = enums[ename].index(vname)
                    graph["nodes"].append({"id":nid,"op":"core.const","version":1,"inputs":{},"outputs":{"value":vtype},"attributes":{"value":tag}})
                    continue
        match = _CONST.match(line)
        if match:
            node_id, value_type, raw = match.groups()
            if _duplicate_name(node_id):
                raise _error(line_no, f"duplicate graph value name {node_id!r} (duplicate node id).")
            attributes = {}
            if value_type in ("i32", "i64", "u64"):  # `const 5 in 1..12 as Month` declares a refinement
                split = _CONST_REFINE.match(raw)
                if split and split.group(4) is not None:
                    raw = split.group(1)
                    attributes["refinement"] = {"name": split.group(4), "min": int(split.group(2)),
                                                "max": int(split.group(3))}
            attributes = {"value": _literal(raw, line_no), **attributes}
            graph["nodes"].append({
                "id": node_id, "op": "core.const", "version": 1, "inputs": {},
                "outputs": {"value": value_type}, "attributes": attributes,
            })
            continue
        match = _MATCH.match(line)
        if match:
            node_id, value_type, scrutinee = match.groups()
            match_current = {"name": node_id, "type": value_type, "scrutinee": scrutinee, "arms": [], "line_no": line_no}
            continue
        match = _HANDLE.match(line)
        if match:
            node_id, value_type, op, args_raw = match.groups()
            if op not in functions or not functions[op].get('fails'):
                raise _error(line_no, f"handle {{}} is only valid for calls to failable fn (declared with 'fails').")
            handle_current = {"name": node_id, "type": value_type, "op": op, "args_raw": args_raw, "arms": [], "line_no": line_no}
            continue
        match = _STRUCT_CTOR.match(line)
        if match:
            node_id, declared_type, ctor_name, args = match.groups()
            if ctor_name in structs and declared_type == ctor_name:
                sdef = structs[ctor_name]
                ctor_args = _arguments(args, line_no)
                if set(ctor_args.keys()) != set(sdef.keys()):
                    raise _error(line_no, f"struct {ctor_name!r} expects fields {list(sdef.keys())!r}.")
                if _duplicate_name(node_id):
                    raise _error(line_no, f"duplicate graph value name {node_id!r} (duplicate node id).")
                resolved_fields: dict[str, str] = {}
                for fname, ftype in sdef.items():
                    ref = _resolve_alias(ctor_args[fname], aliases)
                    base, separator, port = ref.partition(".")
                    port = port if separator else "value"
                    producer = next((node for node in reversed(graph["nodes"]) if node["id"] == base), None)
                    actual_type = producer.get("outputs", {}).get(port) if producer else None
                    if actual_type is None:
                        raise _error(line_no, f"struct field {fname!r} must reference an earlier graph value; got {ref!r}.")
                    if actual_type != ftype:
                        raise _error(line_no, f"struct field {fname!r} expects {ftype}, got {actual_type}.")
                    resolved_fields[fname] = ref
                for fname, ref in resolved_fields.items():
                    aliases[f"{node_id}.{fname}"] = ref
                alias_bases.add(node_id)
                seen_ids.add(node_id)
                continue
        match = _NODE.match(line)
        if match:
            node_id, value_type, op, args, using = match.groups()
            if _duplicate_name(node_id):
                raise _error(line_no, f"duplicate graph value name {node_id!r} (duplicate node id).")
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
            if op in functions:
                inlined, _ = _inline_fn(line_no, node_id, value_type, op, args, using, 0)
                graph["nodes"].extend(inlined)
                continue
            resolved_inputs = {k: _resolve_alias(v, aliases) for k, v in _arguments(args, line_no).items()}
            node = {
                "id": node_id, "op": op, "version": 1, "inputs": resolved_inputs,
                "outputs": {"value": value_type}, "attributes": attributes,
            }
            if using:
                node["capability"] = using
            graph["nodes"].append(node)
            continue
        raise _error(line_no, f"unrecognized statement {line!r}.")

    if struct_current is not None:
        raise _error(struct_current["line_no"], f"struct {struct_current['name']!r} is missing its closing '}}'.")
    if graph is not None:
        raise NovaError("NOVA Text: unterminated graph block; missing '}'.")
    if not module["graphs"]:
        raise NovaError("NOVA Text: at least one graph is required.")
    # Generated match arms go last so the default graph stays a user graph.
    if module.get("graphs"):
        module["graphs"].sort(key=lambda item: item["name"].startswith("__match"))
    return module
