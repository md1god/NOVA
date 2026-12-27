"""Close superseded Dependabot GitHub Actions PRs and delete their obsolete branches.

Safety rules:
- Only PRs authored by ``dependabot[bot]`` whose head is in this repository and whose
  branch starts with ``dependabot/github_actions/`` are considered.
- A PR is superseded only when every action version bumped by its added workflow lines
  is already met or exceeded by an action version pinned on the current default branch.
- A branch is preserved if its current SHA differs from the PR head or another open PR
  uses it; both conditions are rechecked after closing an open superseded PR.
- Merged PR branches are left to the merged-branch pruning workflow. ``--dry-run``
  reports candidates without changing anything.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
USES_RE = re.compile(
    r"uses:\s*([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+)@([^\s#]+)"
    r"(?:\s*#\s*v?([0-9]+(?:\.[0-9]+)*))?"
)
VERSION_RE = re.compile(r"^v?([0-9]+(?:\.[0-9]+)*)$")


def _version(text: str) -> tuple[int, ...] | None:
    match = VERSION_RE.match(text.strip())
    if not match:
        return None
    return tuple(int(part) for part in match.group(1).split("."))


def parse_uses_line(line: str) -> tuple[str, tuple[int, ...]] | None:
    """Return ``(action, version)`` for a workflow ``uses:`` line, if comparable."""
    match = USES_RE.search(line)
    if not match:
        return None
    action, ref, version_comment = match.groups()
    raw_version = version_comment or ref
    version = _version(raw_version)
    if version is None:
        return None
    return action.lower(), version


def action_versions_from_text(text: str) -> dict[str, tuple[int, ...]]:
    """Return the highest referenced version per external action in workflow text."""
    versions: dict[str, tuple[int, ...]] = {}
    for line in text.splitlines():
        parsed = parse_uses_line(line)
        if parsed is None:
            continue
        action, version = parsed
        if action not in versions or version > versions[action]:
            versions[action] = version
    return versions


def merge_max_versions(texts: list[str]) -> dict[str, tuple[int, ...]]:
    versions: dict[str, tuple[int, ...]] = {}
    for text in texts:
        for action, version in action_versions_from_text(text).items():
            if action not in versions or version > versions[action]:
                versions[action] = version
    return versions


def superseded_targets(files: list[dict], main_versions: dict[str, tuple[int, ...]]) -> dict[str, tuple[int, ...]] | None:
    """Return the bumped action versions if every bump is already on the default branch.

    Returns ``None`` when the PR contains no comparable action bump or when any bump is
    still ahead of (or absent from) the default branch.
    """
    targets: dict[str, tuple[int, ...]] = {}
    for file in files:
        patch = file.get("patch") or ""
        for line in patch.splitlines():
            if not line.startswith("+") or line.startswith("+++"):
                continue
            parsed = parse_uses_line(line[1:])
            if parsed is None:
                continue
            action, version = parsed
            if action not in targets or version > targets[action]:
                targets[action] = version
    if not targets:
        return None
    for action, version in targets.items():
        pinned = main_versions.get(action)
        if pinned is None or pinned < version:
            return None
    return targets


def is_dependabot_branch(pr: dict, repo: str) -> bool:
    head = pr.get("head") or {}
    user = (pr.get("user") or {}).get("login")
    return (
        user == "dependabot[bot]"
        and head.get("ref", "").startswith("dependabot/github_actions/")
        and (head.get("repo") or {}).get("full_name") == repo
    )


class GitHub:
    def __init__(self, token: str, repo: str):
        self.token = token
        self.repo = repo

    def request(self, method: str, path: str, body: dict | None = None, raw: bool = False):
        url = path if path.startswith("https://") else API + path
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "nova-dependabot-hygiene",
        }
        if body is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = response.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 404 and method == "DELETE":
                return None
            detail = exc.read().decode("utf-8", "replace")[:300]
            raise RuntimeError(f"GitHub API {method} {path} failed with {exc.code}: {detail}") from None
        if raw:
            return payload.decode("utf-8")
        if not payload:
            return None
        return json.loads(payload)

    def paginate(self, path: str, params: dict) -> list[dict]:
        page = 1
        items: list[dict] = []
        while True:
            query = urllib.parse.urlencode({**params, "per_page": 100, "page": page})
            batch = self.request("GET", f"{path}?{query}")
            if not batch:
                return items
            items.extend(batch)
            page += 1

    def get(self, path: str, raw: bool = False):
        return self.request("GET", path, raw=raw)

    def main_workflow_texts(self, branch: str) -> list[str]:
        listing = self.get(
            f"/repos/{self.repo}/contents/.github/workflows?ref={urllib.parse.quote(branch, safe='')}"
        )
        texts = []
        for entry in listing:
            name = entry.get("name", "")
            if entry.get("type") != "file" or not name.endswith((".yml", ".yaml")):
                continue
            quoted = urllib.parse.quote(name, safe="")
            content = self.get(
                f"/repos/{self.repo}/contents/.github/workflows/{quoted}"
                f"?ref={urllib.parse.quote(branch, safe='')}"
            )
            texts.append(base64.b64decode(content["content"]).decode("utf-8"))
        return texts

    def close_pr(self, number: int, reason: str) -> None:
        self.request("POST", f"/repos/{self.repo}/issues/{number}/comments", {"body": reason})
        self.request("PATCH", f"/repos/{self.repo}/pulls/{number}", {"state": "closed"})

    def open_prs_for_branch(self, branch: str) -> list[dict]:
        """Refresh open PR usage before deleting a potentially reused branch."""
        return [
            pr for pr in self.paginate(f"/repos/{self.repo}/pulls", {"state": "open"})
            if (pr.get("head") or {}).get("ref") == branch
            and ((pr.get("head") or {}).get("repo") or {}).get("full_name") == self.repo
        ]

    def branch_sha(self, branch: str) -> str | None:
        """Read the current branch tip; missing refs are already safe from deletion."""
        ref = urllib.parse.quote(branch, safe="/")
        try:
            data = self.get(f"/repos/{self.repo}/git/ref/heads/{ref}")
        except RuntimeError as exc:
            if "failed with 404" in str(exc):
                return None
            raise
        return (data.get("object") or {}).get("sha")

    def delete_branch(self, branch: str) -> bool:
        ref = urllib.parse.quote(branch, safe="/")
        try:
            self.request("DELETE", f"/repos/{self.repo}/git/refs/heads/{ref}")
        except RuntimeError as exc:
            # A concurrent cleanup or manual deletion can remove the branch first.
            if "failed with 422" in str(exc) and "Reference does not exist" in str(exc):
                return True
            raise
        return True


def _format_targets(targets: dict[str, tuple[int, ...]]) -> str:
    return ", ".join(f"{action}@{'.'.join(map(str, version))}" for action, version in sorted(targets.items()))


def run(github: GitHub, dry_run: bool) -> list[dict]:
    repo_info = github.get(f"/repos/{github.repo}")
    default_branch = repo_info.get("default_branch") or "main"
    main_versions = merge_max_versions(github.main_workflow_texts(default_branch))
    prs = (
        github.paginate(f"/repos/{github.repo}/pulls", {"state": "open"})
        + github.paginate(f"/repos/{github.repo}/pulls", {"state": "closed"})
    )
    results = []
    for pr in prs:
        if not is_dependabot_branch(pr, github.repo):
            continue
        head = pr["head"]
        number = pr["number"]
        branch = head["ref"]
        record = {
            "pr": number,
            "branch": branch,
            "state": pr.get("state"),
            "merged": bool(pr.get("merged_at")),
            "action": "skip",
        }
        if record["merged"]:
            record["reason"] = "merged branch handled by merged-PR pruning"
            results.append(record)
            continue
        files = github.paginate(f"/repos/{github.repo}/pulls/{number}/files", {})
        targets = superseded_targets(files, main_versions)
        if targets is None:
            record["reason"] = "not superseded or no comparable action bumps"
            results.append(record)
            continue
        record["targets"] = {action: ".".join(map(str, version)) for action, version in targets.items()}
        # A branch name can be reused by another PR. Never delete a ref that
        # currently backs a different open PR, even if this older PR is superseded.
        other_open = [
            item for item in github.open_prs_for_branch(branch)
            if item.get("number") != number
        ]
        if other_open:
            record["reason"] = "branch is still used by another open pull request"
            results.append(record)
            continue

        expected_sha = head.get("sha")
        if not isinstance(expected_sha, str) or not expected_sha:
            record["reason"] = "pull request head SHA is unavailable; preserving branch"
            results.append(record)
            continue
        observed_sha = github.branch_sha(branch)
        if observed_sha is None:
            record["reason"] = "branch is already absent"
            results.append(record)
            continue
        if observed_sha != expected_sha:
            record["reason"] = "branch head changed since the pull request snapshot; preserving branch"
            results.append(record)
            continue

        if dry_run:
            record["action"] = "would-close-and-delete" if pr.get("state") == "open" else "would-delete"
            results.append(record)
            continue
        if pr.get("state") == "open":
            github.close_pr(
                number,
                "Superseded: current main already pins equal or newer action versions ("
                + _format_targets(targets)
                + "). Closing and removing the obsolete Dependabot branch automatically.",
            )
            record["closed"] = True
        try:
            # Recheck both branch ownership and ref identity after closing the PR.
            # GitHub's delete-ref endpoint has no expected-SHA compare-and-delete.
            if github.open_prs_for_branch(branch):
                record["action"] = "preserved"
                record["reason"] = "an open pull request now uses this branch"
            elif github.branch_sha(branch) != observed_sha:
                record["action"] = "preserved"
                record["reason"] = "branch head changed before deletion"
            else:
                github.delete_branch(branch)
                record["deleted"] = True
                record["action"] = "closed-and-deleted" if record.get("closed") else "deleted"
        except RuntimeError as exc:
            record["action"] = "delete-failed"
            record["reason"] = str(exc)
        results.append(record)
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", default=os.environ.get("DRY_RUN", "").lower() == "true")
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""))
    parser.add_argument("--token", default=os.environ.get("GITHUB_TOKEN", ""))
    args = parser.parse_args(argv)
    if not args.repo or "/" not in args.repo:
        parser.error("repo must be owner/name (set GITHUB_REPOSITORY or --repo)")
    if not args.token:
        parser.error("token is required (set GITHUB_TOKEN or --token)")
    results = run(GitHub(args.token, args.repo), args.dry_run)
    print(json.dumps({"dry_run": args.dry_run, "results": results}, indent=2, sort_keys=True))
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        lines = ["## Dependabot action hygiene", "", "| PR | Branch | Result |", "|---:|---|---|"]
        for item in results:
            detail = item["action"] + (f" ({item['reason']})" if "reason" in item else "")
            lines.append(f"| #{item['pr']} | `{item['branch']}` | {detail} |")
        with open(summary_path, "a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
