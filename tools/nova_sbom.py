#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nova.deployment import load_strict_json
from nova.supply_chain import Dependency, TrustPolicy, artifact_digest, make_lock, make_sbom, provenance, sign_digest, verify_signature


def _load_json(path: str) -> dict:
    return load_strict_json(Path(path).read_text(encoding="utf-8"))


def _write_json(path: str | None, data: dict) -> None:
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if path:
        Path(path).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


def _deps(items: list[dict]) -> list[Dependency]:
    return [
        Dependency(
            name=item["name"],
            version=item["version"],
            sha256=item["sha256"],
            license=item.get("license", "NOASSERTION"),
        )
        for item in items
    ]


def cmd_lock(args: argparse.Namespace) -> int:
    manifest = _load_json(args.manifest)
    lock = make_lock(_deps(manifest.get("deps", [])))
    _write_json(args.out, lock)
    return 0


def cmd_sbom(args: argparse.Namespace) -> int:
    manifest = _load_json(args.manifest)
    sbom = make_sbom(
        _deps(manifest.get("deps", [])),
        name=manifest["name"],
        version=manifest["version"],
        license=manifest.get("license", "NOASSERTION"),
        licenses=manifest.get("licenses"),
        vulnerability_advisories=manifest.get("vulnerability_advisories", []),
    )
    _write_json(args.out, sbom)
    return 0


def cmd_provenance(args: argparse.Namespace) -> int:
    lock = _load_json(args.lock)
    artifact_digest(lock)
    prov = provenance(lock, builder=args.builder, source=args.source)
    _write_json(args.out, prov)
    return 0


def cmd_sign(args: argparse.Namespace) -> int:
    digest = artifact_digest(_load_json(args.input))
    key = Path(args.key).read_bytes()
    sig = sign_digest(digest, key, key_id=args.key_id)
    _write_json(args.out, sig)
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    sig = _load_json(args.signature)
    key = Path(args.key).read_bytes()
    policy = TrustPolicy(trusted_keys={args.key_id: key})
    ok = policy.verify(sig) if args.key_id else verify_signature(sig, key)
    ok = ok and sig.get("digest") == artifact_digest(_load_json(args.artifact))
    result = {"ok": ok, "key_id": sig.get("key_id"), "digest": sig.get("digest")}
    _write_json(args.out, result)
    return 0 if ok else 1


def cmd_repro_check(args: argparse.Namespace) -> int:
    manifest = _load_json(args.manifest)
    deps = _deps(manifest.get("deps", []))
    a_lock = make_lock(deps)
    b_lock = make_lock(list(reversed(deps)))
    a_sbom = make_sbom(
        deps,
        name=manifest["name"],
        version=manifest["version"],
        license=manifest.get("license", "NOASSERTION"),
        licenses=manifest.get("licenses"),
        vulnerability_advisories=manifest.get("vulnerability_advisories", []),
    )
    b_sbom = make_sbom(
        list(reversed(deps)),
        name=manifest["name"],
        version=manifest["version"],
        license=manifest.get("license", "NOASSERTION"),
        licenses=manifest.get("licenses"),
        vulnerability_advisories=manifest.get("vulnerability_advisories", []),
    )
    published_match = True
    if args.expect_lock:
        published_match = _load_json(args.expect_lock) == a_lock
    if args.expect_sbom:
        published_match = _load_json(args.expect_sbom) == a_sbom and published_match
    result = {
        "ok": a_lock == b_lock and a_sbom == b_sbom and published_match,
        "published_match": published_match,
        "lock_sha256": a_lock["lock_sha256"],
        "sbom_sha256": a_sbom["sbom_sha256"],
        "lock_match": a_lock == b_lock,
        "sbom_match": a_sbom == b_sbom,
    }
    _write_json(args.out, result)
    return 0 if result["ok"] else 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="NOVA supply-chain CLI (lock/SBOM/provenance/sign/verify/reproducible check)")
    sub = p.add_subparsers(dest="cmd", required=True)

    lock = sub.add_parser("lock", help="Generate deterministic lock JSON")
    lock.add_argument("manifest")
    lock.add_argument("--out")
    lock.set_defaults(func=cmd_lock)

    sbom = sub.add_parser("sbom", help="Generate SBOM JSON with license/advisory metadata")
    sbom.add_argument("manifest")
    sbom.add_argument("--out")
    sbom.set_defaults(func=cmd_sbom)

    prov = sub.add_parser("provenance", help="Generate provenance JSON from a lock")
    prov.add_argument("lock")
    prov.add_argument("--builder", required=True)
    prov.add_argument("--source", required=True)
    prov.add_argument("--out")
    prov.set_defaults(func=cmd_provenance)

    sign = sub.add_parser("sign", help="Sign a digest/lock/SBOM/provenance JSON with HMAC-SHA256 key file")
    sign.add_argument("input")
    sign.add_argument("--key", required=True)
    sign.add_argument("--key-id", default="default")
    sign.add_argument("--out")
    sign.set_defaults(func=cmd_sign)

    verify = sub.add_parser("verify", help="Verify signature JSON against a trusted key file")
    verify.add_argument("signature")
    verify.add_argument("--artifact", required=True, help="The lock/SBOM/provenance file that was signed")
    verify.add_argument("--key", required=True)
    verify.add_argument("--key-id", default=None, help="If set, require this trusted key id via TrustPolicy")
    verify.add_argument("--out")
    verify.set_defaults(func=cmd_verify)

    repro = sub.add_parser("repro-check", help="Verify lock/SBOM generation is reproducible for the same manifest")
    repro.add_argument("manifest")
    repro.add_argument("--expect-lock", help="Published lock the rebuild must equal")
    repro.add_argument("--expect-sbom", help="Published SBOM the rebuild must equal")
    repro.add_argument("--out")
    repro.set_defaults(func=cmd_repro_check)

    args = p.parse_args(argv)
    try:
        return args.func(args)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"nova_sbom: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
