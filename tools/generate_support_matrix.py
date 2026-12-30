#!/usr/bin/env python3
"""Generate operation passports and the backend support matrix from live registries.

The browser operation list is exported by web/nova-verify.mjs. Node is required
so the matrix cannot silently drift from the browser verifier.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from nova import native, text_frequency, wasm  # noqa: E402
from nova.core import DEFAULT_LIMITS, INPUT_TYPES, OP_EFFECTS, OPS, VALUE_TYPES  # noqa: E402

FORMAT = "nova.operation-passports/0.1"
JSON_PATH = ROOT / "docs" / "operation-passports.json"
MATRIX_PATH = ROOT / "docs" / "support-matrix.md"
BEGIN = "<!-- BEGIN GENERATED OPERATION PASSPORTS -->"
END = "<!-- END GENERATED OPERATION PASSPORTS -->"
BROWSER_TYPES = {"bool", "i32", "i64", "u64", "f64", "f64[]"}
NODE_QUERY = (
    "import { supportedOperationNames } from './web/nova-verify.mjs'; "
    "console.log(JSON.stringify(supportedOperationNames()));"
)


def browser_operations() -> set[str]:
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Node.js is required to read the browser verifier's live operation registry.")
    result = subprocess.run(
        [node, "--input-type=module", "-e", NODE_QUERY],
        cwd=ROOT, capture_output=True, text=True, check=False, timeout=15,
    )
    if result.returncode:
        raise RuntimeError(
            "Could not read browser verifier operations: "
            + (result.stderr.strip() or f"Node exited {result.returncode}")
        )
    try:
        names = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Browser verifier did not return a JSON operation list.") from exc
    if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
        raise RuntimeError("Browser verifier returned a malformed operation list.")
    if names != sorted(set(names)):
        raise RuntimeError("Browser verifier operation list is not unique and sorted.")
    return set(names)


def operation_domain(name: str) -> str:
    for prefix, domain in (
        ("core.stats.", "statistics"), ("core.text.", "text"), ("core.f64m.", "matrix"),
        ("core.f64a.", "array"), ("core.f64.", "floating-point"),
        ("core.i64.", "signed-64"), ("core.u64.", "unsigned-64"),
        ("core.bytes.", "bytes"), ("core.str.", "text"), ("core.text.", "text"),
        ("core.i32.", "signed-32"), ("core.bool.", "boolean"),
        ("core.file.", "filesystem"), ("core.", "core"),
    ):
        if name.startswith(prefix):
            return domain
    return "other"


def limits_for(name: str, input_types: tuple[str, ...]) -> dict[str, int]:
    out: dict[str, int] = {}
    if "f64[]" in input_types:
        out["max_array_length"] = DEFAULT_LIMITS.max_array_length
    if name in text_frequency.TEXT_FREQUENCY_OPS:
        out["max_text_bytes"] = text_frequency.MAX_TEXT_BYTES
        out["max_frequency_result_bytes"] = text_frequency.MAX_FREQUENCY_RESULT_BYTES
        out["max_tokens"] = DEFAULT_LIMITS.max_array_length
    if name == text_frequency.NGRAM_FREQUENCY_OP:
        out["max_ngram_work"] = text_frequency.MAX_TEXT_FREQUENCY_WORK
    if name.startswith("core.f64m."):
        out["max_matrix_work"] = DEFAULT_LIMITS.max_matrix_work
    if "permutation" in name or (name.startswith("core.stats.scan.") and name.endswith(".p")):
        out["max_permutations"] = DEFAULT_LIMITS.max_permutations
        out["max_permutation_work"] = DEFAULT_LIMITS.max_permutation_work
    if name.startswith("core.region."):
        out["max_region_work"] = DEFAULT_LIMITS.max_region_work
    return out


def build_passports() -> dict[str, Any]:
    browser_ops = browser_operations()
    known_ops = set(OPS)
    backends = {
        "validator": (known_ops, set(INPUT_TYPES) | set(VALUE_TYPES)),
        "interpreter": (known_ops, set(INPUT_TYPES) | set(VALUE_TYPES)),
        "python": (known_ops, set(INPUT_TYPES) | set(VALUE_TYPES)),
        "browser": (browser_ops, BROWSER_TYPES),
        "wasm": (set(wasm.SUPPORTED_OPS), set(wasm.SUPPORTED_TYPES)),
        "native_c11": (set(native.SUPPORTED_OPS), set(native.SUPPORTED_TYPES)),
    }

    passports: list[dict[str, Any]] = []
    for name in sorted(OPS):
        input_names, input_types, output_type = OPS[name]
        effect = OP_EFFECTS.get(name)
        concrete_types = {t for t in (*input_types, output_type) if t != "same"}
        support: dict[str, dict[str, Any]] = {}
        for backend_name, (operations, types) in backends.items():
            if name not in operations:
                entry = {"supported": False, "reason": "operation is not registered by this backend"}
            elif not concrete_types.issubset(types):
                entry = {
                    "supported": False,
                    "reason": "signature contains a value type outside this backend's declared subset",
                }
            else:
                entry = {"supported": True, "reason": None}
            entry["type_subset"] = sorted(types)
            support[backend_name] = entry

        passports.append({
            "name": name,
            "version": 1,
            "domain": operation_domain(name),
            "inputs": [
                {"name": input_name, "type": input_type}
                for input_name, input_type in zip(input_names, input_types)
            ],
            "output": output_type,
            "purity": "effectful" if effect else "pure",
            "effects": list(effect["effects"]) if effect else [],
            "required_authority": effect["requires"] if effect else None,
            "determinism": "host-effect-dependent" if effect else "deterministic for identical validated inputs and limits",
            "budget_limits": limits_for(name, tuple(input_types)),
            "backends": support,
        })

    counts = {
        backend: sum(1 for passport in passports if passport["backends"][backend]["supported"])
        for backend in backends
    }
    return {
        "format": FORMAT,
        "registry_fingerprint": {
            "operation_count": len(passports),
            "first_operation": passports[0]["name"] if passports else None,
            "last_operation": passports[-1]["name"] if passports else None,
        },
        "source": {
            "core_operation_count": len(passports),
            "browser_operation_count": len(browser_ops),
            "wasm_operation_count": len(wasm.SUPPORTED_OPS),
            "native_c11_operation_count": len(native.SUPPORTED_OPS),
        },
        "backend_operation_counts": counts,
        "limitations": [
            "A passport records registration, signature, effects and declared backend subset; it is not proof of semantic equivalence.",
            "Interpreter and Python entries follow the shared Core registry and checked dispatch paths; browser, WASM and native entries are checked against their live operation registries and type subsets.",
            "Unsupported is an explicit rejection boundary, not a failed test or a successful execution.",
            "Control-flow constructs such as core.loop.fold and core.region.if are represented separately from the registered operation table.",
        ],
        "operations": passports,
    }


def render_support_section(document: dict[str, Any]) -> str:
    counts = document["backend_operation_counts"]
    total = document["source"]["core_operation_count"]
    lines = [
        BEGIN,
        "## Generated operation-level passports",
        "",
        "Generated by tools/generate_support_matrix.py from the Core, WASM, native and browser registries.",
        "These rows describe declared registration/signature subsets, not a claim of cross-backend semantic equivalence.",
        "",
        "| Operation | Validator | Interpreter | Python | Browser | WASM | Native C11 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for operation in document["operations"]:
        support = operation["backends"]
        marks = [
            "yes" if support[key]["supported"] else "no"
            for key in ("validator", "interpreter", "python", "browser", "wasm", "native_c11")
        ]
        lines.append("| " + operation["name"] + " | " + " | ".join(marks) + " |")
    lines.extend([
        "",
        "Registered operation counts: " + "; ".join(
            f"{name} {counts[name]}/{total}"
            for name in ("validator", "interpreter", "python", "browser", "wasm", "native_c11")
        ) + ".",
        "",
        "A no means the executor must reject/report this operation as unsupported. The WASM/native columns also enforce the corresponding backend type subset. Effectful operations retain their explicit host-grant requirements; the passport never implies ambient authority.",
        "",
        END,
    ])
    return "\n".join(lines)


def render_matrix(current: str, generated: str) -> str:
    if BEGIN in current and END in current:
        start = current.index(BEGIN)
        end = current.index(END, start) + len(END)
        return current[:start] + generated + current[end:]
    return current.rstrip() + "\n\n" + generated + "\n"


def expected_outputs() -> dict[Path, str]:
    passports = build_passports()
    return {
        JSON_PATH: json.dumps(passports, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        MATRIX_PATH: render_matrix(MATRIX_PATH.read_text(encoding="utf-8"), render_support_section(passports)),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if generated files are stale; do not write")
    args = parser.parse_args(argv)
    try:
        outputs = expected_outputs()
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"support-matrix generation failed: {exc}", file=sys.stderr)
        return 2
    stale = []
    for path, expected in outputs.items():
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != expected:
                stale.append(str(path.relative_to(ROOT)))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(expected, encoding="utf-8")
    if stale:
        print("stale generated support files: " + ", ".join(stale), file=sys.stderr)
        return 1
    if args.check:
        print("operation passports and support matrix are current")
    else:
        print("wrote docs/operation-passports.json and updated docs/support-matrix.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
