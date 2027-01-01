#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nova.app_policy import AccessibilityReport, PermissionPolicy, UpdateManifest, validate_permissions
from nova.deployment import DeployArtifact, load_strict_json, create_package, sign_manifest, verify_manifest_signature, verify_package


def _key_from_env(name: str) -> bytes:
    value = os.environ.get(name)
    if not value:
        raise ValueError(f"required signing key environment variable is not set: {name}")
    return value.encode("utf-8")


def _artifacts(document: dict) -> list[DeployArtifact]:
    if not isinstance(document, dict):
        raise ValueError("deployment input must be a JSON object")
    unknown = set(document) - {"artifacts", "permissions"}
    if unknown:
        raise ValueError(f"deployment input contains unknown fields: {sorted(unknown)}")
    raw_artifacts = document.get("artifacts")
    if not isinstance(raw_artifacts, list):
        raise ValueError("artifacts must be a list")
    result = []
    for item in raw_artifacts:
        if not isinstance(item, dict) or set(item) != {"name", "path", "sha256"}:
            raise ValueError("artifact input has missing or unknown fields")
        result.append(DeployArtifact(**item))
    return result


def _permissions(document: dict) -> list[str]:
    if not isinstance(document, dict):
        raise ValueError("deployment input must be a JSON object")
    return list(validate_permissions(document.get("permissions", [])))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="NOVA deployment signing, packaging, update, permission, and accessibility checks.")
    sub = parser.add_subparsers(dest="command", required=True)

    sign = sub.add_parser("sign", help="sign an artifact manifest")
    sign.add_argument("signer")
    sign.add_argument("manifest")
    sign.add_argument("--key-env", default="NOVA_DEPLOY_SIGNING_KEY")
    sign.add_argument("--output", "-o")

    package = sub.add_parser("package", help="build and sign a deterministic ZIP package")
    package.add_argument("signer")
    package.add_argument("manifest")
    package.add_argument("root")
    package.add_argument("output")
    package.add_argument("--key-env", default="NOVA_DEPLOY_SIGNING_KEY")

    verify = sub.add_parser("verify", help="verify a signed package")
    verify.add_argument("package")
    verify.add_argument("--key-env", default="NOVA_DEPLOY_SIGNING_KEY")

    update = sub.add_parser("verify-update", help="verify an update payload against its HTTPS manifest")
    update.add_argument("manifest")
    update.add_argument("payload")

    permissions = sub.add_parser("permission-check", help="enforce requested host permissions")
    permissions.add_argument("policy")

    accessibility = sub.add_parser("accessibility", help="evaluate a machine-readable accessibility audit")
    accessibility.add_argument("audit")

    args = parser.parse_args(argv)
    try:
        if args.command == "sign":
            document = load_strict_json(Path(args.manifest).read_text(encoding="utf-8"))
            permissions_value = _permissions(document)
            result = sign_manifest(
                _artifacts(document), args.signer, _key_from_env(args.key_env),
                permissions=permissions_value,
            )
            output = json.dumps(result, sort_keys=True, indent=2) + "\n"
            if args.output:
                Path(args.output).write_text(output, encoding="utf-8")
            else:
                print(output, end="")
            return 0

        if args.command == "package":
            document = load_strict_json(Path(args.manifest).read_text(encoding="utf-8"))
            permissions_value = _permissions(document)
            content = create_package(
                args.root, _artifacts(document), args.signer, _key_from_env(args.key_env),
                permissions=permissions_value,
            )
            Path(args.output).write_bytes(content)
            print(json.dumps({"package": args.output, "bytes": len(content)}, sort_keys=True))
            return 0

        if args.command == "verify":
            manifest = verify_package(
                Path(args.package).read_bytes(), _key_from_env(args.key_env)
            )
            print(json.dumps({
                "verified": True,
                "signer": manifest["signer"],
                "manifest_sha256": manifest["manifest_sha256"],
            }, sort_keys=True))
            return 0

        if args.command == "verify-update":
            raw = load_strict_json(Path(args.manifest).read_text(encoding="utf-8"))
            manifest = UpdateManifest(**raw)
            manifest.verify_payload(Path(args.payload).read_bytes())
            print(json.dumps({"verified": True, "app": manifest.app, "version": manifest.version}, sort_keys=True))
            return 0

        if args.command == "permission-check":
            raw = load_strict_json(Path(args.policy).read_text(encoding="utf-8"))
            policy = PermissionPolicy(set(raw.get("granted", [])))
            required = validate_permissions(raw.get("required", []))
            for permission in required:
                policy.require(permission)
            print(json.dumps({"authorized": True, "permissions": list(required)}, sort_keys=True))
            return 0

        if args.command == "accessibility":
            raw = load_strict_json(Path(args.audit).read_text(encoding="utf-8"))
            report = AccessibilityReport.from_audit(
                unlabeled_controls=raw.get("unlabeled_controls", []),
                contrast_ratios=raw.get("contrast_ratios", []),
                keyboard_unreachable=raw.get("keyboard_unreachable", []),
            )
            print(json.dumps({"accessible": report.ok(), "issues": list(report.issues)}, sort_keys=True))
            return 0 if report.ok() else 1

    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError, PermissionError) as exc:
        print(f"nova-sign: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
