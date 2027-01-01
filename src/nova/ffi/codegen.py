from __future__ import annotations

from dataclasses import dataclass
import json
import keyword
import re


C_TYPES = {
    "bool": ("uint8_t", "ctypes.c_uint8", "boolean", 1, 1),
    "i8": ("int8_t", "ctypes.c_int8", "number", 1, 1),
    "u8": ("uint8_t", "ctypes.c_uint8", "number", 1, 1),
    "i16": ("int16_t", "ctypes.c_int16", "number", 2, 2),
    "u16": ("uint16_t", "ctypes.c_uint16", "number", 2, 2),
    "i32": ("int32_t", "ctypes.c_int32", "number", 4, 4),
    "u32": ("uint32_t", "ctypes.c_uint32", "number", 4, 4),
    "i64": ("int64_t", "ctypes.c_int64", "number", 8, 8),
    "u64": ("uint64_t", "ctypes.c_uint64", "number", 8, 8),
    "f32": ("float", "ctypes.c_float", "number", 4, 4),
    "f64": ("double", "ctypes.c_double", "number", 8, 8),
}
IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
C_KEYWORDS = {
    "auto", "break", "case", "char", "const", "continue", "default", "do",
    "double", "else", "enum", "extern", "float", "for", "goto", "if",
    "inline", "int", "long", "register", "restrict", "return", "short",
    "signed", "sizeof", "static", "struct", "switch", "typedef", "union",
    "unsigned", "void", "volatile", "while", "_Alignas", "_Alignof",
    "_Atomic", "_Bool", "_Complex", "_Generic", "_Imaginary", "_Noreturn",
    "_Static_assert", "_Thread_local",
}


@dataclass(frozen=True)
class FnSig:
    """Compatibility helper for the original single-function C-header API."""

    name: str
    ret: str
    args: tuple[tuple[str, str], ...]


def _identifier(value: object, what: str) -> str:
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise ValueError(f"invalid {what}: {value!r}")
    if keyword.iskeyword(value) or value in C_KEYWORDS or value.startswith("__") or (
        value.startswith("_") and len(value) > 1 and value[1].isupper()
    ):
        raise ValueError(f"reserved {what}: {value}")
    return value


def _type(value: object, *, allow_void: bool = False) -> str:
    if not isinstance(value, str):
        raise ValueError("type must be a string")
    if allow_void and value == "void":
        return value
    if value not in C_TYPES:
        raise ValueError(f"unsupported ABI type: {value}")
    return value


def c_header(sig: FnSig) -> str:
    """Return one validated C declaration (kept for API compatibility)."""
    _identifier(sig.name, "function name")
    ret = _type(sig.ret, allow_void=True)
    args = []
    for name, type_name in sig.args:
        _identifier(name, "argument name")
        args.append(f"{'void' if type_name == 'void' else C_TYPES[_type(type_name)][0]} {name}")
    return f"{'void' if ret == 'void' else C_TYPES[ret][0]} {sig.name}({', '.join(args) if args else 'void'});"


def validate_spec(spec: dict) -> dict:
    """Validate the declarative ABI input before generating any output."""
    if not isinstance(spec, dict) or spec.get("format") != "nova.ffi-spec/0.1":
        raise ValueError("format must be nova.ffi-spec/0.1")
    abi = spec.get("abi")
    if not isinstance(abi, dict):
        raise ValueError("abi object is required")
    _identifier(abi.get("name"), "ABI name")
    if abi.get("version") != 1:
        raise ValueError("only ABI version 1 is supported")
    if abi.get("calling_convention") != "cdecl":
        raise ValueError("only cdecl calling convention is supported")
    if abi.get("endianness") not in ("little", "big"):
        raise ValueError("endianness must be little or big")
    if abi.get("pointer_size") not in (4, 8):
        raise ValueError("pointer_size must be 4 or 8")

    structs = spec.get("structs", [])
    functions = spec.get("functions", [])
    if not isinstance(structs, list) or not isinstance(functions, list):
        raise ValueError("structs and functions must be arrays")

    seen = set()
    for struct in structs:
        if not isinstance(struct, dict):
            raise ValueError("each struct must be an object")
        name = _identifier(struct.get("name"), "struct name")
        if name in seen:
            raise ValueError(f"duplicate ABI symbol: {name}")
        seen.add(name)
        fields = struct.get("fields")
        if not isinstance(fields, list) or not fields:
            raise ValueError(f"struct {name} must have at least one field")
        field_names = set()
        for field in fields:
            if not isinstance(field, dict):
                raise ValueError(f"invalid field in {name}")
            field_name = _identifier(field.get("name"), "field name")
            if field_name in field_names:
                raise ValueError(f"duplicate field {name}.{field_name}")
            field_names.add(field_name)
            _type(field.get("type"))

    for fn in functions:
        if not isinstance(fn, dict):
            raise ValueError("each function must be an object")
        name = _identifier(fn.get("name"), "function name")
        if name in seen:
            raise ValueError(f"duplicate ABI symbol: {name}")
        seen.add(name)
        _type(fn.get("return"), allow_void=True)
        args = fn.get("args", [])
        if not isinstance(args, list):
            raise ValueError(f"arguments for {name} must be an array")
        arg_names = set()
        for arg in args:
            if not isinstance(arg, dict):
                raise ValueError(f"invalid argument in {name}")
            arg_name = _identifier(arg.get("name"), "argument name")
            if arg_name in arg_names:
                raise ValueError(f"duplicate argument {name}.{arg_name}")
            arg_names.add(arg_name)
            _type(arg.get("type"))
    return spec


def _align(offset: int, alignment: int) -> int:
    return (offset + alignment - 1) // alignment * alignment


def abi_layout(spec: dict) -> dict:
    """Compute the versioned, deterministic C ABI layout contract."""
    validate_spec(spec)
    structs = {}
    for struct in spec.get("structs", []):
        offset = 0
        maximum_alignment = 1
        fields = []
        for field in struct["fields"]:
            type_name = field["type"]
            c_type, _, _, size, alignment = C_TYPES[type_name]
            offset = _align(offset, alignment)
            fields.append({
                "name": field["name"],
                "type": type_name,
                "c_type": c_type,
                "offset": offset,
                "size": size,
                "alignment": alignment,
            })
            offset += size
            maximum_alignment = max(maximum_alignment, alignment)
        structs[struct["name"]] = {
            "size": _align(offset, maximum_alignment),
            "alignment": maximum_alignment,
            "fields": fields,
        }
    functions = {}
    for fn in spec.get("functions", []):
        functions[fn["name"]] = {
            "return": fn["return"],
            "args": [{"name": a["name"], "type": a["type"]} for a in fn.get("args", [])],
            "calling_convention": spec["abi"]["calling_convention"],
        }
    return {
        "format": "nova.ffi-abi/1",
        "abi": dict(spec["abi"]),
        "structs": structs,
        "functions": functions,
    }


def validate_abi_compatibility(spec: dict, observed: dict) -> None:
    """Fail closed if a consumer's recorded ABI layout differs from the spec."""
    expected = abi_layout(spec)
    if not isinstance(observed, dict):
        raise ValueError("observed ABI report must be an object")
    if observed != expected:
        raise ValueError("ABI incompatibility: observed layout does not match the declared ABI")


def _c_type(type_name: str) -> str:
    return "void" if type_name == "void" else C_TYPES[type_name][0]


def _python_type(type_name: str) -> str:
    return "None" if type_name == "void" else C_TYPES[type_name][1]


def _ts_type(type_name: str) -> str:
    if type_name == "void":
        return "void"
    return C_TYPES[type_name][2]


def _generate_header(spec: dict, layout: dict) -> str:
    lines = [
        "/* Generated by NOVA U6-5; do not edit. */",
        "#ifndef NOVA_GENERATED_FFI_H",
        "#define NOVA_GENERATED_FFI_H",
        "#include <stddef.h>",
        "#include <stdint.h>",
        "",
    ]
    for struct in spec.get("structs", []):
        lines.append(f"typedef struct {struct['name']} {{")
        for field in struct["fields"]:
            lines.append(f"    {_c_type(field['type'])} {field['name']};")
        lines.extend([f"}} {struct['name']};", ""])
    for fn in spec.get("functions", []):
        args = ", ".join(f"{_c_type(a['type'])} {a['name']}" for a in fn.get("args", [])) or "void"
        lines.append(f"{_c_type(fn['return'])} {fn['name']}({args});")
    if spec.get("functions"):
        lines.append("")
    for name, item in layout["structs"].items():
        lines.append(f'_Static_assert(sizeof({name}) == {item["size"]}, "{name} size ABI mismatch");')
        for field in item["fields"]:
            lines.append(
                f'_Static_assert(offsetof({name}, {field["name"]}) == {field["offset"]}, '
                f'"{name}.{field["name"]} ABI mismatch");'
            )
    lines.extend(["", "#endif", ""])
    return "\n".join(lines)


def _generate_python(spec: dict, layout: dict) -> str:
    lines = [
        '"""Generated ctypes declarations and ABI assertions for NOVA."""',
        "import ctypes",
        "",
    ]
    for struct in spec.get("structs", []):
        lines.extend([f"class {struct['name']}(ctypes.Structure):", "    _fields_ = ["])
        for field in struct["fields"]:
            lines.append(f"        ({field['name']!r}, {_python_type(field['type'])}),")
        lines.extend(["    ]", ""])
        expected = layout["structs"][struct["name"]]
        lines.append(f"assert ctypes.sizeof({struct['name']}) == {expected['size']}, 'ABI size mismatch'")
        for field in expected["fields"]:
            lines.append(
                f"assert {struct['name']}.{field['name']}.offset == {field['offset']}, "
                f"'ABI offset mismatch: {struct['name']}.{field['name']}'"
            )
        lines.append("")
    lines.extend(["def configure_library(library):", '    """Set ctypes signatures and reject missing ABI symbols."""'])
    for fn in spec.get("functions", []):
        lines.extend([
            f"    try:",
            f"        function = library.{fn['name']}",
            f"    except AttributeError as exc:",
            f"        raise AttributeError('missing ABI symbol: {fn['name']}') from exc",
            f"    function.restype = {_python_type(fn['return'])}",
            f"    function.argtypes = [{', '.join(_python_type(a['type']) for a in fn.get('args', []))}]",
        ])
    lines.extend(["    return library", ""])
    return "\n".join(lines)


def _generate_typescript(spec: dict) -> str:
    lines = ["// Generated by NOVA U6-5; do not edit.", ""]
    for struct in spec.get("structs", []):
        lines.append(f"export interface {struct['name']} {{")
        for field in struct["fields"]:
            lines.append(f"  {field['name']}: {_ts_type(field['type'])};")
        lines.extend(["}", ""])
    for fn in spec.get("functions", []):
        args = ", ".join(f"{a['name']}: {_ts_type(a['type'])}" for a in fn.get("args", []))
        lines.append(f"export function {fn['name']}({args}): {_ts_type(fn['return'])};")
    return "\n".join(lines).rstrip() + "\n"


def generate_bindings(spec: dict) -> dict[str, str]:
    """Generate C, ctypes-Python, TypeScript, and ABI contract files."""
    validate_spec(spec)
    layout = abi_layout(spec)
    return {
        "nova_ffi.h": _generate_header(spec, layout),
        "nova_ffi.py": _generate_python(spec, layout),
        "nova_ffi.d.ts": _generate_typescript(spec),
        "nova_ffi.abi.json": json.dumps(layout, sort_keys=True, indent=2) + "\n",
    }
