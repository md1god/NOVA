#!/usr/bin/env python3
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def _manifest_path(project_dir: Path) -> Path:
    return project_dir / "nova.project.json"


def _resolve_within(project_dir: Path, rel: str, label: str) -> Path:
    if not isinstance(rel, str) or not rel.strip():
        raise ValueError(f"invalid project manifest: {label}")
    if "\x00" in rel:
        raise ValueError(f"invalid project manifest: {label}")
    candidate = Path(rel)
    if candidate.is_absolute():
        raise ValueError(f"invalid project manifest: {label} must be relative")
    if any(part == ".." for part in rel.replace("\\", "/").split("/")):
        raise ValueError(f"invalid project manifest: {label} must not contain '..'")
    root = project_dir.resolve()
    resolved = (root / candidate).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"invalid project manifest: {label} escapes project directory") from exc
    return resolved


def load_project(path: str):
    p = Path(path)
    m = json.loads(_manifest_path(p).read_text(encoding="utf-8"))
    if not isinstance(m.get("name"), str) or not m["name"].strip():
        raise ValueError("invalid project manifest: name")
    entry = _resolve_within(p, m.get("entry"), "entry")
    if not entry.is_file():
        raise ValueError(f"missing entry: {m['entry']}")
    build = m.get("build", {})
    if not isinstance(build, dict):
        raise ValueError("invalid project manifest: build")
    _resolve_within(p, build.get("out_dir", "build"), "build.out_dir")
    return m


def init_project(project_dir: Path, *, name: str, entry: str = "src/main.nova.json", force: bool = False) -> dict:
    if not isinstance(name, str) or not name.strip():
        raise ValueError("invalid project manifest: name")
    entry_path = _resolve_within(project_dir, entry, "entry")
    project_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "format": "nova.project/0.1",
        "name": name,
        "entry": entry,
        "build": {"out_dir": "build"},
        "run": {"entry": entry},
        "debug": {"trace": True},
    }
    mpath = _manifest_path(project_dir)
    if mpath.exists() and not force:
        raise FileExistsError(f"project already exists: {mpath}")
    entry_path.parent.mkdir(parents=True, exist_ok=True)
    if not entry_path.exists():
        sample = {
            "format": "nova.graph/0.1",
            "module": name,
            "graphs": [{
                "name": "main",
                "nodes": [
                    {"id": "a", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 1}},
                    {"id": "b", "op": "core.const", "version": 1, "inputs": {}, "outputs": {"value": "i32"}, "attributes": {"value": 2}},
                    {"id": "sum", "op": "core.i32.add.checked", "version": 1, "inputs": {"left": "a.value", "right": "b.value"}, "outputs": {"value": "i32"}, "attributes": {}}
                ],
                "outputs": {"out": "sum.value"}
            }]
        }
        entry_path.write_text(json.dumps(sample, indent=2), encoding="utf-8")
    mpath.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def build_project(project_dir: Path) -> dict:
    m = load_project(str(project_dir))
    out_dir = _resolve_within(project_dir, m.get("build", {}).get("out_dir", "build"), "build.out_dir")
    out_dir.mkdir(parents=True, exist_ok=True)
    entry = _resolve_within(project_dir, m["entry"], "entry")
    # validate/load via nova core
    from nova.core import validate_module
    doc = json.loads(entry.read_text(encoding="utf-8"))
    schedules = validate_module(doc)
    artifact = {
        "format": "nova.build/0.1",
        "project": m["name"],
        "entry": m["entry"],
        "graphs": list(schedules.keys()),
        "schedules": {k: list(v) for k, v in schedules.items()},
        "status": "ok",
    }
    out = out_dir / "build.json"
    out.write_text(json.dumps(artifact, indent=2), encoding="utf-8")
    return artifact


def run_project(project_dir: Path) -> dict:
    build = build_project(project_dir)
    m = load_project(str(project_dir))
    entry = _resolve_within(project_dir, m["entry"], "entry")
    doc = json.loads(entry.read_text(encoding="utf-8"))
    from nova.core import execute_module
    graphs = {g["name"]: g for g in doc.get("graphs", [])}
    gname = "main" if "main" in graphs else next(iter(graphs))
    outputs = execute_module(doc, gname)
    return {
        "format": "nova.run/0.1",
        "project": m["name"],
        "entry": m["entry"],
        "graph": gname,
        "build": build["status"],
        "outputs": outputs,
        "status": "ok",
    }


def debug_project(project_dir: Path) -> dict:
    m = load_project(str(project_dir))
    build = build_project(project_dir)
    entry = _resolve_within(project_dir, m["entry"], "entry")
    doc = json.loads(entry.read_text(encoding="utf-8"))
    from nova.graph_view import build_source_machine_inspection
    graphs = doc.get("graphs", [])
    g = graphs[0] if graphs else {"name": "main", "nodes": []}
    debug = {
        "format": "nova.debug/0.1",
        "project": m["name"],
        "entry": m["entry"],
        "manifest": m,
        "build": build,
        "schedule_inspection": build_source_machine_inspection(g),
    }
    try:
        from nova.graph_view import build_source_to_c_inspection
        debug["c_inspection"] = build_source_to_c_inspection(doc, g.get("name"))
    except Exception as e:
        debug["c_inspection_error"] = str(e)
    debug["status"] = "ok"
    return debug


def package_ui_index(project_dir: Path) -> dict:
    # package UI data model (used by web/package-ui.html)
    from nova.packages import LocalRegistry
    reg_dir = project_dir / ".nova" / "registry"
    index = {"format": "nova.package-ui/0.1", "project": load_project(str(project_dir))["name"], "packages": []}
    if reg_dir.exists():
        registry = LocalRegistry(str(reg_dir))
        for meta in sorted(registry.manifests.rglob("*.json")):
            try:
                info = json.loads(meta.read_text(encoding="utf-8"))
                name = info["name"]
                version = info["version"]
                payload = registry.resolve(name, version)
                manifest = payload["manifest"]
                index["packages"].append({
                    "name": name,
                    "version": version,
                    "deps": list(manifest.get("deps", [])),
                    "digest": info["digest"],
                })
            except Exception:
                continue
    return index


def cmd_init(args):
    m = init_project(Path(args.path), name=args.name, entry=args.entry, force=args.force)
    print(json.dumps(m, indent=2))
    return 0


def cmd_build(args):
    print(json.dumps(build_project(Path(args.path)), indent=2))
    return 0


def cmd_run(args):
    print(json.dumps(run_project(Path(args.path)), indent=2))
    return 0


def cmd_debug(args):
    print(json.dumps(debug_project(Path(args.path)), indent=2))
    return 0


def cmd_package_ui(args):
    idx = package_ui_index(Path(args.path))
    out = Path(args.out) if args.out else None
    if out:
        out.write_text(json.dumps(idx, indent=2), encoding="utf-8")
    print(json.dumps(idx, indent=2))
    return 0


def main(argv):
    ap = argparse.ArgumentParser(prog="nova_project.py", description="NOVA project wizard and build/run/debug workflows")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init", help="Project wizard: initialize a NOVA project")
    p.add_argument("path")
    p.add_argument("--name", required=True)
    p.add_argument("--entry", default="src/main.nova.json")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("build", help="Build/validate project")
    p.add_argument("path")
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("run", help="Run project entry")
    p.add_argument("path")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("debug", help="Debug project (inspection + build)")
    p.add_argument("path")
    p.set_defaults(func=cmd_debug)

    p = sub.add_parser("package-ui", help="Emit package UI index JSON")
    p.add_argument("path")
    p.add_argument("--out")
    p.set_defaults(func=cmd_package_ui)

    args = ap.parse_args(argv[1:])
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))