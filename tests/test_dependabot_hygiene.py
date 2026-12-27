import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location(
    "prune_superseded_dependabot", ROOT / "tools" / "prune_superseded_dependabot.py"
)
hygiene = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(hygiene)


class FakeGitHub:
    repo = "md1god/NOVA"

    def __init__(self, pulls, files, branch_shas=None, branch_sha_sequences=None):
        self.pulls = pulls
        self.files = files
        self.branch_shas = branch_shas or {}
        self.branch_sha_sequences = branch_sha_sequences or {}
        self.closed = []
        self.closed_numbers = set()
        self.deleted = []

    def get(self, path):
        self.repo_path = path
        return {"default_branch": "main"}

    def paginate(self, path, params):
        if path.endswith("/pulls"):
            state = params.get("state")
            return [pr for pr in self.pulls if pr["state"] == state]
        if path.endswith("/files"):
            number = int(path.split("/")[-2])
            return self.files.get(number, [])
        raise AssertionError(path)

    def main_workflow_texts(self, branch):
        self.branch = branch
        return [
            "- uses: actions/setup-node@abc # v7.1.0\n",
            "- uses: actions/checkout@def # v7.0.1\n",
        ]

    def close_pr(self, number, reason):
        self.closed.append((number, reason))
        self.closed_numbers.add(number)

    def open_prs_for_branch(self, branch):
        return [
            pr for pr in self.pulls
            if pr["state"] == "open"
            and pr["number"] not in self.closed_numbers
            and pr["head"]["ref"] == branch
            and pr["head"]["repo"]["full_name"] == self.repo
        ]

    def branch_sha(self, branch):
        sequence = self.branch_sha_sequences.get(branch)
        if sequence:
            return sequence.pop(0)
        return self.branch_shas.get(branch)

    def delete_branch(self, branch):
        self.deleted.append(branch)
        return True


class DependabotHygieneTests(unittest.TestCase):
    def test_parse_tag_and_sha_comment_versions(self):
        self.assertEqual(
            hygiene.parse_uses_line("      - uses: actions/setup-node@v7"),
            ("actions/setup-node", (7,)),
        )
        self.assertEqual(
            hygiene.parse_uses_line(
                "      - uses: actions/setup-node@949feb2413d6458794dcd2491c4babbbce0c15c1 # v7.1.0"
            ),
            ("actions/setup-node", (7, 1, 0)),
        )
        self.assertEqual(
            hygiene.parse_uses_line(
                "      - uses: github/codeql-action/init@abc123 # v3.28.0"
            ),
            ("github/codeql-action/init", (3, 28, 0)),
        )
        self.assertIsNone(hygiene.parse_uses_line("      - uses: actions/setup-node@deadbeef"))

    def test_main_pins_supersede_older_bumps(self):
        patch = [{
            "filename": ".github/workflows/tests.yml",
            "patch": "@@ -1 +1 @@\n-      - uses: actions/setup-node@v4\n+      - uses: actions/setup-node@v7\n",
        }]
        main = hygiene.merge_max_versions(["- uses: actions/setup-node@abc # v7.1.0\n"])
        self.assertEqual(
            hygiene.superseded_targets(patch, main),
            {"actions/setup-node": (7,)},
        )

    def test_newer_bump_or_missing_action_is_not_superseded(self):
        patch = [{
            "filename": ".github/workflows/tests.yml",
            "patch": "+      - uses: actions/setup-node@v8\n",
        }]
        main = hygiene.merge_max_versions(["- uses: actions/setup-node@abc # v7.1.0\n"])
        self.assertIsNone(hygiene.superseded_targets(patch, main))
        self.assertIsNone(hygiene.superseded_targets(patch, {}))

    def test_every_bumped_action_must_be_superseded(self):
        patch = [{
            "filename": ".github/workflows/tests.yml",
            "patch": (
                "+      - uses: actions/checkout@v7\n"
                "+      - uses: actions/setup-node@v7\n"
            ),
        }]
        main = hygiene.merge_max_versions([
            "- uses: actions/checkout@abc # v7.0.1\n"
            "- uses: actions/setup-node@def # v6.0.0\n"
        ])
        self.assertIsNone(hygiene.superseded_targets(patch, main))
        main = hygiene.merge_max_versions([
            "- uses: actions/checkout@abc # v7.0.1\n"
            "- uses: actions/setup-node@def # v7.0.0\n"
        ])
        self.assertIsNotNone(hygiene.superseded_targets(patch, main))

    def test_removed_lines_do_not_count_as_targets(self):
        patch = [{
            "filename": ".github/workflows/tests.yml",
            "patch": "-      - uses: actions/setup-node@v4\n",
        }]
        main = hygiene.merge_max_versions(["- uses: actions/setup-node@abc # v7.1.0\n"])
        self.assertIsNone(hygiene.superseded_targets(patch, main))

    def test_only_same_repo_action_dependabot_branches_are_candidates(self):
        repo = "md1god/NOVA"
        good = {
            "user": {"login": "dependabot[bot]"},
            "head": {"ref": "dependabot/github_actions/actions/setup-node-7", "repo": {"full_name": repo}},
        }
        other_repo = {
            "user": {"login": "dependabot[bot]"},
            "head": {"ref": "dependabot/github_actions/actions/setup-node-7", "repo": {"full_name": "fork/NOVA"}},
        }
        human = {
            "user": {"login": "someone"},
            "head": {"ref": "dependabot/github_actions/actions/setup-node-7", "repo": {"full_name": repo}},
        }
        pip = {
            "user": {"login": "dependabot[bot]"},
            "head": {"ref": "dependabot/pip/requests-2.32", "repo": {"full_name": repo}},
        }
        self.assertTrue(hygiene.is_dependabot_branch(good, repo))
        self.assertFalse(hygiene.is_dependabot_branch(other_repo, repo))
        self.assertFalse(hygiene.is_dependabot_branch(human, repo))
        self.assertFalse(hygiene.is_dependabot_branch(pip, repo))

    def test_run_closes_superseded_prs_and_deletes_obsolete_branches(self):
        repo = "md1god/NOVA"
        branch = "dependabot/github_actions/actions/setup-node-7"
        head = {"ref": branch, "sha": "sha-setup", "repo": {"full_name": repo}}
        dependabot = {"login": "dependabot[bot]"}
        pulls = [
            {"number": 66, "state": "closed", "merged_at": None, "user": dependabot, "head": head},
            {"number": 67, "state": "open", "merged_at": None, "user": dependabot,
             "head": {"ref": "dependabot/github_actions/actions/setup-node-8", "sha": "sha-node8", "repo": {"full_name": repo}}},
            {"number": 68, "state": "closed", "merged_at": "2026-12-20T00:00:00Z",
             "user": dependabot, "head": head},
            {"number": 69, "state": "open", "merged_at": None, "user": dependabot,
             "head": {"ref": "dependabot/github_actions/actions/checkout-7", "sha": "sha-checkout", "repo": {"full_name": repo}}},
        ]
        files = {
            66: [{"patch": "-      - uses: actions/setup-node@v4\n+      - uses: actions/setup-node@v7\n"}],
            67: [{"patch": "-      - uses: actions/setup-node@v7\n+      - uses: actions/setup-node@v8\n"}],
            69: [{"patch": "-      - uses: actions/checkout@v4\n+      - uses: actions/checkout@v7\n"}],
        }
        branch_shas = {branch: "sha-setup",
                       "dependabot/github_actions/actions/setup-node-8": "sha-node8",
                       "dependabot/github_actions/actions/checkout-7": "sha-checkout"}
        fake = FakeGitHub(pulls, files, branch_shas=branch_shas)
        results = hygiene.run(fake, dry_run=False)
        self.assertEqual(fake.branch, "main")
        self.assertEqual([number for number, _ in fake.closed], [69])
        self.assertEqual(set(fake.deleted), {branch, "dependabot/github_actions/actions/checkout-7"})
        by_pr = {item["pr"]: item for item in results}
        self.assertEqual(by_pr[66]["action"], "deleted")
        self.assertEqual(by_pr[67]["action"], "skip")
        self.assertEqual(by_pr[68]["action"], "skip")
        self.assertEqual(by_pr[69]["action"], "closed-and-deleted")

        fake = FakeGitHub(pulls, files, branch_shas=branch_shas)
        results = hygiene.run(fake, dry_run=True)
        self.assertEqual(fake.closed, [])
        self.assertEqual(fake.deleted, [])
        self.assertEqual(
            {item["pr"]: item["action"] for item in results},
            {66: "would-delete", 67: "skip", 68: "skip", 69: "would-close-and-delete"},
        )


    def test_preserves_branch_reused_by_another_open_pr(self):
        repo = "md1god/NOVA"
        branch = "dependabot/github_actions/actions/setup-node-7"
        pulls = [
            {"number": 70, "state": "closed", "merged_at": None,
             "user": {"login": "dependabot[bot]"},
             "head": {"ref": branch, "sha": "same-sha", "repo": {"full_name": repo}}},
            {"number": 71, "state": "open", "merged_at": None,
             "user": {"login": "dependabot[bot]"},
             "head": {"ref": branch, "sha": "same-sha", "repo": {"full_name": repo}}},
        ]
        files = {
            70: [{"patch": "+      - uses: actions/setup-node@v7\n"}],
            71: [{"patch": ""}],
        }
        fake = FakeGitHub(pulls, files, branch_shas={branch: "same-sha"})
        results = hygiene.run(fake, dry_run=False)
        self.assertEqual(fake.deleted, [])
        self.assertEqual(fake.closed, [])
        self.assertEqual({item["pr"]: item["action"] for item in results},
                         {70: "skip", 71: "skip"})
        self.assertIn("another open pull request", next(item for item in results if item["pr"] == 70)["reason"])

    def test_preserves_branch_when_head_changed_since_pr_snapshot(self):
        repo = "md1god/NOVA"
        branch = "dependabot/github_actions/actions/setup-node-7"
        pulls = [{
            "number": 72, "state": "closed", "merged_at": None,
            "user": {"login": "dependabot[bot]"},
            "head": {"ref": branch, "sha": "old-sha", "repo": {"full_name": repo}},
        }]
        files = {72: [{"patch": "+      - uses: actions/setup-node@v7\n"}]}
        fake = FakeGitHub(pulls, files, branch_shas={branch: "new-sha"})
        results = hygiene.run(fake, dry_run=False)
        self.assertEqual(fake.deleted, [])
        self.assertEqual(results[0]["action"], "skip")
        self.assertIn("head changed", results[0]["reason"])

    def test_rechecks_branch_sha_after_closing_pr(self):
        repo = "md1god/NOVA"
        branch = "dependabot/github_actions/actions/setup-node-7"
        pulls = [{
            "number": 73, "state": "open", "merged_at": None,
            "user": {"login": "dependabot[bot]"},
            "head": {"ref": branch, "sha": "same-sha", "repo": {"full_name": repo}},
        }]
        files = {73: [{"patch": "+      - uses: actions/setup-node@v7\n"}]}
        fake = FakeGitHub(
            pulls, files,
            branch_sha_sequences={branch: ["same-sha", "moved-sha"]},
        )
        results = hygiene.run(fake, dry_run=False)
        self.assertEqual([number for number, _ in fake.closed], [73])
        self.assertEqual(fake.deleted, [])
        self.assertEqual(results[0]["action"], "preserved")
        self.assertEqual(results[0]["reason"], "branch head changed before deletion")

    def test_workflow_is_scheduled_and_manual_only(self):
        text = (ROOT / ".github" / "workflows" / "prune-superseded-dependabot.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("schedule:", text)
        self.assertIn("workflow_dispatch:", text)
        self.assertNotIn("pull_request:", text)
        self.assertNotIn("push:", text)
        self.assertIn("tools/prune_superseded_dependabot.py", text)


if __name__ == "__main__":
    unittest.main()
