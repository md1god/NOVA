"""The autopilot must merge good work by itself and refuse everything else."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("autopilot", ROOT / "tools" / "autopilot.py")
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)

# Stands in for `opencode run`: writes the change as author, answers as reviewer.
FAKE_OPENCODE = r'''
import os, pathlib, sys
# Real OpenCode works in --dir (and PWD), not in the process cwd: mimic that.
folder = sys.argv[sys.argv.index("--dir") + 1]
assert os.environ["PWD"] == folder, "PWD must point at the task folder"
os.chdir(folder)
assert "--print-logs" in sys.argv, "provider errors must reach the output"
task = pathlib.Path(".autopilot-task.md")
if sys.argv[sys.argv.index("-m") + 1] == "bad/model":
    print("Error: no credentials")
elif "autopilot-review" in sys.argv[-1]:
    print("VERDICT: " + os.environ.get("FAKE_VERDICT", "APPROVE"))
elif "probe.txt" in task.read_text():
    pathlib.Path("probe.txt").write_text("ready\n")
else:
    pathlib.Path(os.environ.get("FAKE_FILE", "src/lane.py")).write_text("VALUE = 2\n")
    pathlib.Path("docs/changes").mkdir(parents=True, exist_ok=True)
    pathlib.Path("tests/test_new.py").write_text("def test_value():\n    pass\n")
    pathlib.Path("docs/changes/T1.md").write_text("changed\nSTATUS: complete\n")
'''
# Stands in for `gh`: a merge moves main in the local bare remote.
FAKE_GH = r'''
import os, subprocess, sys
if sys.argv[1:3] == ["run", "list"]:
    query = sys.argv[sys.argv.index("--jq") + 1]
    if query.endswith("// 0"):
        print(os.environ.get("FAKE_PREVIOUS_RUN", "0"))
    else:
        print(os.environ.get("FAKE_RUN_ID", "7"))
elif sys.argv[1:3] == ["run", "watch"]:
    sys.exit(int(os.environ.get("FAKE_CI", "0")))
elif sys.argv[1:3] == ["run", "view"]:
    sha = os.environ.get("FAKE_CI_SHA")
    if not sha:
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    print(sha + "\tsuccess")
elif sys.argv[1:3] == ["pr", "merge"]:
    subprocess.check_call(["git", "push", "-q", "origin", "HEAD:main"])
'''
TASK = {"id": "T1", "title": "demo", "owns": ["src/lane.py", "tests/*"], "details": "demo"}


class AutopilotTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        env = mock.patch.dict(os.environ, {
            "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"})
        env.start()
        self.addCleanup(env.stop)
        self.origin, self.repo = self.root / "origin.git", self.root / "repo"
        self.git(self.root, "init", "-q", "--bare", "-b", "main", str(self.origin))
        self.git(self.root, "clone", "-q", str(self.origin), str(self.repo))
        self.write("src/lane.py", "VALUE = 1\n")
        self.write("tests/test_lane.py", "def test_one():\n    pass\n")
        self.write("conformance/case.json", "{}\n")
        self.git(self.repo, "add", "-A")
        self.git(self.repo, "commit", "-qm", "base")
        self.git(self.repo, "push", "-q", "origin", "HEAD:main")
        (self.root / "opencode.py").write_text(FAKE_OPENCODE)
        (self.root / "gh.py").write_text(FAKE_GH)

    def git(self, cwd, *args):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                              text=True).stdout

    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def autopilot(self, **options):
        options.setdefault("checks", [[sys.executable, "-c", "pass"]])
        return pilot.Autopilot(
            self.repo, self.root / "work", [TASK], pilot.Models(["a/one", "b/two", "c/three"]),
            opencode=[sys.executable, str(self.root / "opencode.py")],
            gh=[sys.executable, str(self.root / "gh.py")],
            sleep=lambda _: None, log=lambda _: None, **options)

    def remote_file(self, name):
        return self.git(self.root, "--git-dir", str(self.origin), "show", f"main:{name}")

    def test_failed_check_keeps_a_useful_diagnostic_tail(self):
        auto = self.autopilot()
        output = "prefix\n" + ("x" * 17000) + "\nUNIQUE-DIAGNOSTIC"
        with mock.patch.object(auto, "run_untrusted", return_value=(1, output)):
            failures = auto.run_checks(self.repo)
        self.assertEqual(len(failures), 1)
        self.assertIn("UNIQUE-DIAGNOSTIC", failures[0])
        self.assertGreater(len(failures[0]), 12000)

    def test_dispatch_preflight_runs_verbose_unittest_tests(self):
        command = pilot.default_checks("dispatch")[0]
        self.assertEqual(
            command,
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        )

    def test_good_change_is_merged_without_a_human(self):
        state = self.autopilot().run_all()
        self.assertEqual(state["T1"]["status"], "done")
        self.assertEqual(self.remote_file("src/lane.py"), "VALUE = 2\n")
        saved = json.loads((self.root / "work" / "state.json").read_text())
        self.assertEqual(saved["T1"]["status"], "done")

    def test_a_new_worktree_does_not_break_another_tasks_worktree(self):
        # In CI a running task's worktree belongs to another user with mode 0700,
        # so the runner cannot stat it. Hiding the directory has the same effect.
        auto = self.autopilot()
        first = auto.new_worktree({"id": "T1"})
        hidden = first.with_name("T1.hidden")
        first.rename(hidden)
        auto.new_worktree({"id": "T2"})
        hidden.rename(first)
        self.assertEqual(pilot.fork_point(first), pilot.git(self.repo, "rev-parse", "origin/main"))
        # and a retry of the same task still gets a fresh worktree, locked or not
        shutil.rmtree(first)
        self.assertTrue((auto.new_worktree({"id": "T1"}) / "src" / "lane.py").is_file())
        self.assertTrue((auto.new_worktree({"id": "T1"}) / "src" / "lane.py").is_file())

    def test_the_provider_error_is_shown_instead_of_silence(self):
        # A rate-limited OpenCode hangs after its header; only its error log says why.
        reason = "AI_APICallError: Rate limit exceeded: free-models-per-day"
        out = ('> build \u00b7 m\ntimestamp=t level=ERROR message="stream error" ' + "x" * 300
               + f' error.error="{reason}"\n> build \u00b7 m\n')
        self.assertEqual(pilot.tail(out), reason)
        self.assertTrue(pilot.QUOTA.search(out))

    def assert_nothing_merged(self, environment, **options):
        with mock.patch.dict(os.environ, environment):
            auto = self.autopilot(max_attempts=1, **options)
            state = auto.run_all()
        self.assertEqual(state["T1"]["status"], "blocked")
        self.assertEqual(self.remote_file("src/lane.py"), "VALUE = 1\n")

    def test_only_models_that_can_edit_a_file_are_used(self):
        auto, messages = self.autopilot(), []
        auto.log = messages.append
        auto.models.names = ["a/one", "bad/model"]
        self.assertEqual(auto.usable_models(), ["a/one"])
        self.assertIn("no credentials", "".join(messages))
        self.assertEqual(self.remote_file("src/lane.py"), "VALUE = 1\n")

    def test_preflight_waits_and_probes_transient_failures_again(self):
        auto, waits, calls = self.autopilot(), [], []
        auto.log = lambda message: None
        auto.models.names = ["a/one", "a/two", "b/three", "c/gone"]
        answers = {"a/one": [(True, "")],
                   "a/two": [(False, "Rate limit exceeded"), (True, "")],
                   "b/three": [(False, "Unexpected server error"), (True, "")],
                   "c/gone": [(False, "Function x Not found for account y")]}

        def probe(model, index, timeout):
            calls.append(model)
            return answers[model].pop(0)

        auto.probe = probe
        found = auto.usable_models(minimum=3, wait=5, sleep=waits.append)
        self.assertEqual(found, ["a/one", "a/two", "b/three"])
        self.assertEqual(waits, [5])
        self.assertEqual(calls.count("c/gone"), 1)  # never retried

    def test_preflight_gives_up_at_the_deadline(self):
        auto, waits = self.autopilot(), []
        auto.log = lambda message: None
        auto.models.names = ["a/one"]
        auto.probe = lambda *a: (False, "Rate limit exceeded")
        auto.deadline = time.time() + 1
        self.assertEqual(auto.usable_models(minimum=3, wait=60, sleep=waits.append), [])
        self.assertEqual(waits, [])

    def test_preflight_bounds_transient_provider_retries(self):
        auto, waits, calls = self.autopilot(), [], []
        auto.log = lambda message: None
        auto.models.names = ["a/one"]

        def probe(model, index, timeout):
            calls.append((model, timeout))
            return False, "Rate limit exceeded"

        auto.probe = probe
        self.assertEqual(auto.usable_models(minimum=3, wait=5, sleep=waits.append), [])
        self.assertEqual(calls, [("a/one", pilot.MODEL_PROBE_TIMEOUT)] * 2)
        self.assertEqual(waits, [5])

    def test_key_report_never_shows_the_key(self):
        lines = pilot.key_report({"GROQ_API_KEY": "sekret123"}, opener=lambda request: 200)
        text = "\n".join(lines)
        self.assertNotIn("sekret123", text)
        self.assertIn("GROQ_API_KEY: present, provider answered 200", text)
        self.assertIn("OPENROUTER_API_KEY: MISSING", text)

    def test_permanent_failures_are_told_apart_from_quota(self):
        self.assertTrue(pilot.permanent_failure("Function 'x': Not found for account"))
        self.assertFalse(pilot.permanent_failure("Free usage limit reached"))

    def test_model_discovery_filters_to_explicit_free_tiers(self):
        listed = [
            "groq/openai/gpt-oss-120b",
            "google/gemini-3.8-flash",
            "openrouter/cohere/north-mini-code:free",
            "openrouter/example/fast:free",
            "opencode/big-pickle",
            "opencode/beam-free",
            "opencode/other:free",
        ]
        script = self.root / "list.py"
        script.write_text("print(" + repr("\n".join(listed)) + ")\n")
        self.assertEqual(
            sorted(pilot.find_models([sys.executable, str(script)], self.repo)),
            sorted([
                "openrouter/cohere/north-mini-code:free",
                "openrouter/example/fast:free",
                "opencode/beam-free",
                "opencode/other:free",
            ]),
        )

    def test_model_allowlist_rejects_unmarked_metered_models(self):
        allowed = pilot.model_is_allowed_without_metered_api
        self.assertTrue(allowed("openrouter/cohere/north-mini-code:free"))
        self.assertTrue(allowed("opencode/beam-free"))
        self.assertFalse(allowed("google/gemini-3.8-flash"))
        self.assertFalse(allowed("groq/openai/gpt-oss-120b"))
        self.assertFalse(allowed("opencode/big-pickle"))
        self.assertFalse(allowed("codex/gpt-6.3-astra"))
        self.assertTrue(allowed("codex/gpt-6.3-astra", codex_enabled=True))

    def test_explicit_model_overrides_are_filtered_before_use(self):
        requested = [
            "openrouter/cohere/north-mini-code:free",
            "google/gemini-3.8-flash",
            "opencode/beam-free",
            "opencode/big-pickle",
            "codex/gpt-6.3-astra",
        ]
        allowed, rejected = pilot.filter_model_selection(requested, codex_enabled=True)
        self.assertEqual(allowed, [
            "openrouter/cohere/north-mini-code:free",
            "opencode/beam-free",
            "codex/gpt-6.3-astra",
        ])
        self.assertEqual(rejected, [
            "google/gemini-3.8-flash",
            "opencode/big-pickle",
        ])

    def test_codex_models_require_isolated_ci_and_chatgpt_auth_file(self):
        with mock.patch.dict(os.environ, {
            "GITHUB_ACTIONS": "true",
            "NOVA_AUTOPILOT_ISOLATION": "1",
            "CODEX_AUTH_JSON": '{"tokens":{}}',
        }, clear=True):
            names = pilot.find_models([], self.repo, ["codex"])
        self.assertEqual(names, [
            "codex/gpt-6.3-astra", "codex/gpt-6.2-sol", "codex/gpt-6.1-terra"
        ])
        with mock.patch.dict(os.environ, {
            "GITHUB_ACTIONS": "true",
            "NOVA_AUTOPILOT_ISOLATION": "1",
            "OPENAI_API_KEY": "api-key-value",
        }, clear=True):
            self.assertEqual(pilot.find_models([], self.repo, ["codex"]), [])

    def test_codex_jsonl_parser_ignores_non_object_and_malformed_lines(self):
        output = "[]\nnot-json\n" + json.dumps({
            "type": "item.completed",
            "item": {"type": "agent_message", "text": "VERDICT: APPROVE"},
        })
        self.assertEqual(pilot.Autopilot.codex_message(output), "VERDICT: APPROVE")

    def test_codex_cli_exec_uses_locked_down_profile_and_extracts_agent_text(self):
        auto = self.autopilot()
        auto.codex = ["/usr/bin/codex"]
        auto.ci_sandbox = True
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {
            "GITHUB_ACTIONS": "true",
            "NOVA_AUTOPILOT_ISOLATION": "1",
            "CODEX_AUTH_JSON": '{"tokens":{"access_token":"secret-auth-value"}}',
        }):
            pilot.write_codex_home(tmp, self.repo, os.environ["CODEX_AUTH_JSON"])
            auto.sandbox_homes[TASK["id"]] = tmp
            event = json.dumps({
                "type": "item.completed",
                "item": {"type": "agent_message", "text": "VERDICT: APPROVE secret-auth-value"},
            })
            with mock.patch.object(auto, "run_untrusted", return_value=(0, event)) as mocked:
                output = auto.agent(TASK, self.repo, "codex/gpt-6.3-astra",
                                    "review this", pilot.REVIEW_PERMISSION)
        command = mocked.call_args.args[1]
        self.assertIn("exec", command)
        self.assertIn("--ask-for-approval", command)
        self.assertIn("default_permissions=nova_autopilot", command)
        self.assertNotIn("--sandbox", command)
        self.assertEqual(command[command.index("--model") + 1], "gpt-6.3-astra")
        self.assertEqual(output, "VERDICT: APPROVE ***")

    def test_edits_to_shared_documents_are_dropped_not_fatal(self):
        self.write("docs/changes/T1.md", "STATUS: complete\n")
        self.write("src/lane.py", "VALUE = 2\n")
        self.write("tests/test_value.py", "def test_value():\n    assert 1\n")
        self.write("docs/ROADMAP-PROGRESS.md", "done\n")
        self.assertEqual(pilot.gate_changes(self.repo, TASK), [])
        self.assertFalse((self.repo / "docs" / "ROADMAP-PROGRESS.md").exists())

    def test_rejected_files_do_not_poison_the_next_attempt(self):
        self.write("docs/changes/T1.md", "STATUS: complete\n")
        self.write("src/lane.py", "VALUE = 2\n")
        self.write("tests/test_value.py", "def test_value():\n    assert 1\n")
        self.write("src/other.py", "X = 1\n")
        self.write("conformance/case.json", "[]\n")
        self.assertTrue(pilot.gate_changes(self.repo, TASK))
        pilot.discard_rejected(self.repo, TASK)
        self.assertEqual(pilot.gate_changes(self.repo, TASK), [])
        self.assertEqual((self.repo / "src" / "lane.py").read_text(), "VALUE = 2\n")

    def test_rejected_in_scope_changes_are_discarded_not_kept(self):
        # in-scope code change rejected for a non-policy reason (no new test) must be rolled back
        self.write("docs/changes/T1.md", "STATUS: complete\n")
        self.write("src/lane.py", "BROKEN = 999\n")
        problems = pilot.gate_changes(self.repo, TASK)
        self.assertTrue(problems)
        self.assertFalse(any("forbidden" in p or "outside this task" in p for p in problems))
        pilot.discard_rejected(self.repo, TASK)
        self.assertEqual((self.repo / "src" / "lane.py").read_text(), "VALUE = 1\n")
        status = pilot.git(self.repo, "status", "--short").strip()
        self.assertEqual(status, "")

    def test_a_hung_model_is_cut_off_early(self):
        seen, real = [], pilot.run

        def record(cmd, cwd, env=None, timeout=3600):
            if "--auto" in cmd:
                seen.append(timeout)
            return real(cmd, cwd, env, timeout)

        with mock.patch.object(pilot, "run", record):
            self.autopilot().run_all()
        self.assertEqual(seen, [1800, 600, 600])

    def test_a_push_race_is_retested_not_rewritten(self):
        real, moved, messages = pilot.run, [], []

        def racing(cmd, *args, **kwargs):
            if "watch" in cmd and not moved:  # someone else reaches main during CI
                moved.append(True)
                self.write("other.txt", "x\n")
                self.git(self.repo, "add", "other.txt")
                self.git(self.repo, "commit", "-qm", "someone else")
                self.git(self.repo, "push", "-q", "origin", "HEAD:main")
            return real(cmd, *args, **kwargs)

        with mock.patch.object(pilot, "run", racing):
            auto = self.autopilot(ci="dispatch")
            auto.log = messages.append
            state = auto.run_all()
        self.assertEqual(state["T1"]["status"], "done")
        self.assertEqual(sum("attempt " in message for message in messages), 1)
        self.assertEqual(self.remote_file("other.txt"), "x\n")
        self.assertEqual(self.remote_file("src/lane.py"), "VALUE = 2\n")

    def test_review_quorum_is_not_reduced_when_too_few_models_exist(self):
        auto = self.autopilot(reviews=2)
        auto.models.names = ["a/one", "b/two"]
        self.assertEqual(
            auto.review(TASK, self.repo, "a/one"),
            ["need 2 independent reviewers; only 1 available"],
        )

    def test_one_approval_does_not_satisfy_a_two_reviewer_quorum(self):
        auto = self.autopilot(reviews=2)
        auto.agent = lambda *args, **kwargs: "VERDICT: APPROVE"
        with mock.patch.object(auto.models, "pick", side_effect=["b/two", None]):
            self.assertEqual(auto.review(TASK, self.repo, "a/one"), [pilot.NO_REVIEWER])

    def test_reviewer_rejection_blocks_the_merge(self):
        self.assert_nothing_merged({"FAKE_VERDICT": "REJECT wrong"})

    def test_missing_verdict_blocks_the_merge(self):
        self.assert_nothing_merged({"FAKE_VERDICT": "looks fine"})

    def test_failing_checks_block_the_merge(self):
        self.assert_nothing_merged({}, checks=[[sys.executable, "-c", "raise SystemExit(1)"]])

    def test_change_outside_the_lane_blocks_the_merge(self):
        self.assert_nothing_merged({"FAKE_FILE": "src/other.py"})

    def test_actions_mode_merges_only_after_ci(self):
        with mock.patch.dict(os.environ, {"FAKE_CI": "1"}):
            state = self.autopilot(ci="dispatch", max_attempts=1).run_all()
        self.assertEqual(state["T1"]["status"], "blocked")
        self.assertEqual(self.remote_file("src/lane.py"), "VALUE = 1\n")
        (self.root / "work" / "state.json").unlink()
        state = self.autopilot(ci="dispatch").run_all()
        self.assertEqual(state["T1"]["status"], "done")
        self.assertEqual(self.remote_file("src/lane.py"), "VALUE = 2\n")

    def test_dispatch_refuses_to_merge_when_ci_tested_a_different_sha(self):
        with mock.patch.dict(os.environ, {"FAKE_CI_SHA": "deadbeef"}):
            state = self.autopilot(ci="dispatch", max_attempts=1).run_all()
        self.assertEqual(state["T1"]["status"], "blocked")
        self.assertEqual(self.remote_file("src/lane.py"), "VALUE = 1\n")

    def test_dispatch_does_not_reuse_an_older_successful_run(self):
        with mock.patch.dict(os.environ, {"FAKE_PREVIOUS_RUN": "7", "FAKE_RUN_ID": "7"}):
            state = self.autopilot(ci="dispatch", max_attempts=1).run_all()
        self.assertEqual(state["T1"]["status"], "blocked")
        self.assertEqual(self.remote_file("src/lane.py"), "VALUE = 1\n")

    def test_a_fresh_machine_learns_finished_work_from_main(self):
        self.autopilot().run_all()
        (self.root / "work" / "state.json").unlink()
        auto = self.autopilot()
        auto.sync_with_main()
        self.assertEqual(auto.state["T1"]["status"], "done")

    def test_state_file_rejects_non_object_json(self):
        state_file = self.root / "work" / "state.json"
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text("[]", "utf-8")
        with self.assertRaisesRegex(ValueError, "must be a JSON object"):
            self.autopilot()

    def test_state_file_rejects_malformed_entries(self):
        state_file = self.root / "work" / "state.json"
        state_file.parent.mkdir(parents=True, exist_ok=True)
        invalid = (
            '{"T1": null}',
            '{"T1": {"status": "unknown", "rounds": 0}}',
            '{"T1": {"status": "done", "rounds": -1}}',
            '{"T1": {"status": "done", "rounds": true}}',
        )
        for content in invalid:
            state_file.write_text(content, "utf-8")
            with self.subTest(content=content):
                with self.assertRaises(ValueError):
                    self.autopilot()

    def test_state_file_rejects_duplicate_json_keys(self):
        state_file = self.root / "work" / "state.json"
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(
            '{"T1": {"status": "ready", "status": "done", "rounds": 0}}',
            "utf-8",
        )
        with self.assertRaisesRegex(ValueError, "duplicate JSON object key"):
            self.autopilot()

    def test_state_file_rejects_oversized_input_before_json_parsing(self):
        state_file = self.root / "work" / "state.json"
        state_file.parent.mkdir(parents=True, exist_ok=True)
        with state_file.open("wb") as stream:
            stream.truncate(pilot.MAX_STATE_BYTES + 1)
        with self.assertRaisesRegex(ValueError, "exceeds"):
            self.autopilot()

    def test_state_save_does_not_follow_a_preexisting_temp_symlink(self):
        if os.name == "nt":
            self.skipTest("symlink creation may require elevated Windows privileges")
        state_file = self.root / "work" / "state.json"
        state_file.parent.mkdir(parents=True, exist_ok=True)
        victim = self.root / "victim.txt"
        victim.write_text("do not overwrite", "utf-8")
        (state_file.parent / "state.tmp").symlink_to(victim)
        auto = self.autopilot()
        auto.state = {"T1": {"status": "done", "rounds": 0}}
        auto.save()
        self.assertEqual(victim.read_text("utf-8"), "do not overwrite")
        self.assertTrue((state_file.parent / "state.tmp").is_symlink())
        self.assertEqual(json.loads(state_file.read_text("utf-8")), auto.state)

    def test_state_file_rejects_invalid_json_without_resetting(self):
        state_file = self.root / "work" / "state.json"
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text('{"T1":', "utf-8")
        with self.assertRaisesRegex(ValueError, "invalid JSON in autopilot state"):
            self.autopilot()

    def test_code_without_a_new_test_is_refused(self):
        self.write("docs/changes/T1.md", "STATUS: complete\n")
        self.write("src/lane.py", "VALUE = 2\n")
        self.assertEqual(pilot.gate_changes(self.repo, TASK),
                         ["a new test is required to prove this change"])

    def test_a_note_alone_is_refused_on_a_code_task(self):
        self.write("docs/changes/T1.md", "STATUS: complete\n")
        self.assertEqual(pilot.gate_changes(self.repo, TASK),
                         ["a new test is required to prove this change"])
        self.write("docs/changes/T1.md", "STATUS: partial\n")
        self.assertEqual(pilot.gate_changes(self.repo, TASK),
                         ["a new test is required to prove this change"])
        self.assertEqual(pilot.gate_changes(self.repo, dict(TASK, owns=["docs/x.md"])), [])

    def test_removed_assertions_are_refused(self):
        self.write("tests/test_value.py", "def test_value():\n    assert 1\n")
        self.git(self.repo, "add", "-A")
        self.git(self.repo, "commit", "-qm", "assertion")
        self.git(self.repo, "push", "-q", "origin", "HEAD:main")
        self.write("tests/test_value.py",
                   "def test_value():\n    pass\ndef test_more():\n    pass\n")
        self.write("docs/changes/T1.md", "STATUS: partial\n")
        self.assertEqual(pilot.gate_changes(self.repo, TASK),
                         ["assertions were removed from tests"])

    def test_docs_task_waits_for_terminal_states_and_running_tasks_are_not_rescheduled(self):
        tasks = [{"id": "A", "owns": ["a"]}, {"id": "DOCS", "owns": ["d"], "last": True}]
        for status in ("running", "in_progress"):
            with self.subTest(status=status):
                self.assertEqual(pilot.ready_tasks(tasks, {"A": {"status": status}}, {}), [])
        self.assertEqual(
            pilot.ready_tasks(tasks, {"A": {"status": "ready"}}, {}),
            [tasks[0]],
        )
        self.assertEqual(pilot.ready_tasks(tasks, {"A": {"status": "running"}}, {"A": tasks[0]}), [])
        self.assertEqual(pilot.ready_tasks(tasks, {"A": {"status": "blocked"}}, {}), [tasks[1]])
        self.assertEqual(pilot.ready_tasks(tasks, {"A": {"status": "done"}}, {}), [tasks[1]])

    def test_secrets_stay_out_of_tests_and_commits(self):
        with mock.patch.dict(os.environ, {"DEMO_API_KEY": "s3cret-value", "GH_TOKEN": "gh-token-value"}):
            self.assertNotIn("DEMO_API_KEY", pilot.child_env(self.repo))
            agent = pilot.child_env(self.repo, pilot.AUTHOR_PERMISSION)
            self.assertIn("DEMO_API_KEY", agent)
            self.assertNotIn("GH_TOKEN", agent)
            self.assertEqual(pilot.AUTHOR_PERMISSION["permission"]["bash"], "deny")
            self.assertEqual(pilot.AUTHOR_PERMISSION["permission"]["webfetch"], "deny")
            self.write("docs/changes/T1.md", "s3cret-value\nSTATUS: partial\n")
            self.write("tests/test_secret.py", "def test_secret():\n    pass\n")
            self.assertEqual(pilot.gate_changes(self.repo, TASK),
                             ["a secret value appears in the change"])

    def test_ci_isolation_requires_explicit_opt_in(self):
        with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "true"}, clear=True):
            self.assertFalse(self.autopilot().ci_sandbox)
        with mock.patch.dict(os.environ, {
            "GITHUB_ACTIONS": "true",
            "NOVA_AUTOPILOT_ISOLATION": "1",
        }, clear=True), mock.patch.object(
            pilot, "stage_shared_rust_toolchain",
            return_value={"bin": "/fake/rust/bin", "rustup_home": "/fake/rustup"},
        ) as stage_toolchain:
            self.assertEqual(self.autopilot().ci_sandbox, os.name != "nt")
            stage_toolchain.assert_called_once()

    def test_codex_auth_file_is_selected_without_exporting_credentials_or_provider_keys(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {
            "GITHUB_ACTIONS": "true",
            "NOVA_AUTOPILOT_ISOLATION": "1",
            "CODEX_AUTH_JSON": '{"tokens":{"access_token":"private"}}',
            "OPENAI_API_KEY": "api-key-value",
            "OPENROUTER_API_KEY": "provider-key-value",
        }, clear=True):
            pilot.write_codex_home(tmp, self.repo, os.environ["CODEX_AUTH_JSON"])
            codex_home = Path(tmp) / ".codex"
            child = pilot.child_env(self.repo, pilot.AUTHOR_PERMISSION, home=tmp, codex=True)
        self.assertEqual(child["CODEX_HOME"], str(codex_home))
        self.assertNotIn("CODEX_AUTH_JSON", child)
        self.assertNotIn("OPENAI_API_KEY", child)
        self.assertNotIn("OPENROUTER_API_KEY", child)
        self.assertNotIn("OPENCODE_CONFIG_CONTENT", child)

    @unittest.skipUnless(os.name == "posix", "requires POSIX no-follow file APIs")
    def test_codex_auth_writer_rejects_symlinked_home_and_auth_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home"
            outside = root / "outside"
            home.mkdir()
            outside.mkdir()
            (home / ".codex").symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(RuntimeError, "symlinked or non-directory Codex home"):
                pilot.write_codex_home(home, self.repo, '{"tokens":{}}')
            self.assertFalse((outside / "auth.json").exists())

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "home"
            outside = root / "outside"
            (home / ".codex").mkdir(parents=True)
            outside.mkdir()
            victim = outside / "victim.json"
            victim.write_text("do not overwrite")
            (home / ".codex" / "auth.json").symlink_to(victim)
            with self.assertRaisesRegex(RuntimeError, "unsafe Codex credential file"):
                pilot.write_codex_home(home, self.repo, '{"tokens":{}}')
            self.assertEqual(victim.read_text(), "do not overwrite")

    def test_codex_permission_profile_denies_credential_home_and_filters_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            worktree = Path(tmp) / "worktree"
            home.mkdir()
            worktree.mkdir()
            config = pilot.codex_config(home, worktree)
        self.assertIn('default_permissions = "nova_autopilot"', config)
        self.assertIn('":minimal" = "read"', config)
        self.assertIn(json.dumps(str(home.resolve())) + ' = "deny"', config)
        self.assertIn(json.dumps(str(worktree.resolve())) + ' = "write"', config)
        self.assertIn("ignore_default_excludes = false", config)
        self.assertIn('exclude = ["CODEX_HOME", "CODEX_AUTH_JSON"]', config)
        self.assertIn("enabled = false", config)

    def test_codex_auth_json_is_redacted_from_logs(self):
        with mock.patch.dict(os.environ, {"CODEX_AUTH_JSON": '{"access_token":"secret-auth-value"}'}):
            self.assertEqual(pilot.redact("response secret-auth-value"),
                             "response ***")
            self.assertEqual(pilot.redact("token: secret-auth-value"),
                             "token: ***")

    def test_ci_children_receive_only_allowlisted_model_credentials(self):
        with mock.patch.dict(os.environ, {
            "GITHUB_ACTIONS": "true",
            "NOVA_AUTOPILOT_ISOLATION": "1",
            "PATH": "/usr/bin:/bin",
            "OPENROUTER_API_KEY": "model-key-value",
            "OPENAI_API_KEY": "codex-api-key-value",
            "GH_TOKEN": "github-token-value",
            "ACTIONS_ID_TOKEN_REQUEST_TOKEN": "oidc-token-value",
            "ARBITRARY_PASSWORD": "other-secret-value",
            "MDM1_DIR": "/private/reference",
        }, clear=True):
            agent = pilot.child_env(self.repo, pilot.AUTHOR_PERMISSION, home="/tmp/nova-home")
            checks = pilot.child_env(self.repo, home="/tmp/nova-home")

        self.assertEqual(agent["OPENROUTER_API_KEY"], "model-key-value")
        self.assertEqual(agent["OPENAI_API_KEY"], "codex-api-key-value")
        self.assertNotIn("GH_TOKEN", agent)
        self.assertNotIn("ACTIONS_ID_TOKEN_REQUEST_TOKEN", agent)
        self.assertNotIn("ARBITRARY_PASSWORD", agent)
        self.assertNotIn("MDM1_DIR", agent)
        self.assertNotIn("OPENROUTER_API_KEY", checks)
        self.assertNotIn("OPENCODE_CONFIG_CONTENT", checks)
        self.assertEqual(agent["HOME"], "/tmp/nova-home")

    def test_ci_children_use_a_staged_readonly_rust_toolchain(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runner_home = root / "runner"
            cargo_bin = runner_home / ".cargo" / "bin"
            rustup_home = runner_home / ".rustup"
            cargo_bin.mkdir(parents=True)
            (rustup_home / "toolchains" / "stable" / "bin").mkdir(parents=True)
            private_toolchain_binary = root / "private-rustc"
            private_toolchain_binary.write_text(
                "#!/bin/sh\necho staged-rustc-ok\n", encoding="utf-8"
            )
            private_toolchain_binary.chmod(0o700)
            (rustup_home / "toolchains" / "stable" / "bin" / "rustc").symlink_to(
                private_toolchain_binary
            )
            (rustup_home / "settings.toml").write_text(
                'version = "12"\ndefault_toolchain = "stable"\n', encoding="utf-8"
            )
            rustup = cargo_bin / "rustup"
            rustup.write_text("#!/bin/sh\necho cargo-shim-ok\n", encoding="utf-8")
            rustup.chmod(0o700)
            unrelated = cargo_bin / "credential-helper"
            unrelated.write_text("#!/bin/sh\necho unrelated\n", encoding="utf-8")
            unrelated.chmod(0o700)
            (cargo_bin / "cargo").symlink_to("rustup")
            # Simulate a private runner HOME: another task UID cannot traverse it.
            runner_home.chmod(0o700)
            (runner_home / ".cargo").chmod(0o700)
            rustup_home.chmod(0o700)
            shared = root / "shared-rust"
            root.chmod(0o755)

            with mock.patch.dict(os.environ, {
                "CARGO_HOME": str(runner_home / ".cargo"),
                "RUSTUP_HOME": str(rustup_home),
            }, clear=True):
                staged = pilot.stage_shared_rust_toolchain(runner_home, shared)

            task_home = root / "task-home"
            task_home.mkdir(mode=0o755)
            task_rustup_home = pilot.prepare_task_rustup_home(task_home, staged)
            with mock.patch.dict(os.environ, {
                "GITHUB_ACTIONS": "true",
                "NOVA_AUTOPILOT_ISOLATION": "1",
                "PATH": "/usr/bin:/bin",
                "HOME": str(runner_home),
            }, clear=True):
                child = pilot.child_env(
                    self.repo, home=str(task_home), rust_toolchain=staged
                )

            self.assertEqual(child["PATH"].split(os.pathsep)[0], staged["bin"])
            self.assertEqual(child["RUSTUP_HOME"], task_rustup_home)
            self.assertNotEqual(child["RUSTUP_HOME"], staged["rustup_home"])
            self.assertEqual(child["CARGO_HOME"], str(task_home / ".cargo"))
            self.assertNotEqual(child["CARGO_HOME"], str(runner_home / ".cargo"))
            local_rustup = Path(child["RUSTUP_HOME"])
            self.assertTrue((local_rustup / "settings.toml").is_file())
            self.assertTrue((local_rustup / "update-hashes").is_dir())
            self.assertTrue((local_rustup / "downloads").is_dir())
            self.assertTrue((local_rustup / "tmp").is_dir())
            self.assertTrue((local_rustup / "toolchains").is_symlink())
            self.assertEqual(
                (local_rustup / "toolchains").resolve(),
                Path(staged["rustup_home"]) / "toolchains",
            )
            staged_rustc = local_rustup / "toolchains" / "stable" / "bin" / "rustc"
            self.assertTrue(staged_rustc.is_file())
            self.assertFalse(staged_rustc.is_symlink())
            self.assertIn("staged-rustc-ok", staged_rustc.read_text(encoding="utf-8"))
            self.assertFalse((shared / ".cargo").exists())
            self.assertFalse((Path(staged["rustup_home"]) / "downloads").exists())
            self.assertFalse((Path(staged["bin"]) / "credential-helper").exists())
            self.assertEqual(
                subprocess.run(
                    [str(Path(staged["bin"]) / "cargo"), "--version"],
                    capture_output=True, text=True, check=True,
                ).stdout.strip(),
                "cargo-shim-ok",
            )

    @unittest.skipUnless(os.name == "posix" and os.environ.get("GITHUB_ACTIONS") == "true",
                         "requires a GitHub-hosted Linux runner")
    def test_staged_rust_toolchain_is_executable_by_an_isolated_uid(self):
        sudo = pilot.shutil.which("sudo")
        useradd = pilot.shutil.which("useradd")
        if not sudo or not useradd:
            self.skipTest("sudo/useradd is unavailable")
        privilege = subprocess.run([sudo, "-n", "true"], capture_output=True, text=True)
        if privilege.returncode:
            self.skipTest("current process is already unprivileged")

        username = f"nova-rust-probe-{os.getpid()}"
        subprocess.run(
            [sudo, "-n", useradd, "--system", "--no-create-home", "--user-group",
             "--shell", "/usr/sbin/nologin", username],
            check=True, capture_output=True, text=True,
        )
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                root.chmod(0o755)
                runner_home = root / "runner"
                cargo_bin = runner_home / ".cargo" / "bin"
                rustup_home = runner_home / ".rustup"
                cargo_bin.mkdir(parents=True)
                (rustup_home / "toolchains" / "stable" / "bin").mkdir(parents=True)
                (rustup_home / "settings.toml").write_text(
                    'version = "12"\ndefault_toolchain = "stable"\n', encoding="utf-8"
                )
                rustup = cargo_bin / "rustup"
                rustup.write_text(
                    '#!/bin/sh\nprintf "updated" > "$RUSTUP_HOME/update-hashes/cargo-probe"\necho isolated-cargo-ok\n',
                    encoding="utf-8",
                )
                rustup.chmod(0o700)
                (cargo_bin / "cargo").symlink_to("rustup")
                runner_home.chmod(0o700)
                (runner_home / ".cargo").chmod(0o700)
                rustup_home.chmod(0o700)

                with mock.patch.dict(os.environ, {
                    "CARGO_HOME": str(runner_home / ".cargo"),
                    "RUSTUP_HOME": str(rustup_home),
                }, clear=True):
                    staged = pilot.stage_shared_rust_toolchain(
                        runner_home, root / "shared-rust"
                    )
                task_home = root / "task-home"
                task_home.mkdir(mode=0o700)
                pilot.prepare_task_rustup_home(task_home, staged)
                sandbox = self.autopilot()
                sandbox.ci_sandbox = True
                sandbox.change_owner(task_home, username)
                try:
                    with mock.patch.dict(os.environ, {
                        "GITHUB_ACTIONS": "true",
                        "NOVA_AUTOPILOT_ISOLATION": "1",
                        "PATH": "/usr/bin:/bin",
                        "HOME": str(runner_home),
                    }, clear=True):
                        env = pilot.child_env(
                            self.repo, home=str(task_home), rust_toolchain=staged
                        )

                    program = (
                        "import os, pathlib, shutil, subprocess\n"
                        "cargo = shutil.which('cargo')\n"
                        "assert cargo, 'cargo is not visible to the isolated UID'\n"
                        "rustup = pathlib.Path(os.environ['RUSTUP_HOME'])\n"
                        "assert (rustup / 'settings.toml').is_file()\n"
                        "assert (rustup / 'toolchains' / 'stable').is_dir()\n"
                        "assert (rustup / 'toolchains').is_symlink()\n"
                        "assert (rustup / 'update-hashes').is_dir()\n"
                        "assert os.access(rustup / 'update-hashes', os.W_OK)\n"
                        "assert not os.access(rustup / 'toolchains' / 'stable' / 'bin', os.W_OK)\n"
                        "result = subprocess.run([cargo, '--version'], capture_output=True, text=True)\n"
                        "assert result.returncode == 0, result.stderr\n"
                        "assert (rustup / 'update-hashes' / 'cargo-probe').read_text() == 'updated'\n"
                        "print(result.stdout.strip())\n"
                    )
                    code, output = pilot.run_as_user(
                        [sys.executable, "-c", program], root, env, username, timeout=30
                    )
                    self.assertEqual(code, 0, output)
                    self.assertIn("isolated-cargo-ok", output)
                finally:
                    # Restore runner ownership before TemporaryDirectory cleanup;
                    # otherwise the runner cannot remove the mode-0700 task home.
                    sandbox.change_owner(task_home, f"{os.getuid()}:{os.getgid()}")
        finally:
            subprocess.run([sudo, "-n", "userdel", username], check=True,
                           capture_output=True, text=True)
            subprocess.run([sudo, "-n", "groupdel", username], check=False,
                           capture_output=True, text=True)

    def test_procfs_isolation_probe_is_valid_python(self):
        source = pilot.procfs_isolation_probe()
        compile(source, "<procfs-isolation-probe>", "exec")
        self.assertIn("PROBE_PARENT_PID", source)
        self.assertIn("/proc/{pid}/environ", source)
        self.assertIn("runner process environment is not readable", source)

    @unittest.skipUnless(os.name == "posix" and os.environ.get("GITHUB_ACTIONS") == "true",
                         "requires a GitHub-hosted Linux runner")
    def test_distinct_os_user_cannot_read_runner_process_environment(self):
        sudo = pilot.shutil.which("sudo")
        if not sudo:
            self.skipTest("sudo is unavailable")
        privilege = subprocess.run([sudo, "-n", "true"], capture_output=True, text=True)
        if privilege.returncode:
            self.skipTest("current process is already unprivileged")

        username = f"nova-probe-{os.getpid()}"
        subprocess.run(
            [sudo, "-n", pilot.shutil.which("useradd"), "--system", "--no-create-home",
             "--user-group", "--shell", "/usr/sbin/nologin", username],
            check=True, capture_output=True, text=True,
        )
        try:
            code, output = pilot.run_as_user(
                [sys.executable, "-c", pilot.procfs_isolation_probe()],
                Path(tempfile.gettempdir()),
                {
                    "PATH": os.environ.get("PATH", os.defpath),
                    "HOME": tempfile.gettempdir(),
                    "PROBE_PARENT_PID": str(os.getpid()),
                },
                username,
                timeout=30,
            )
            self.assertEqual(code, 0, output)
            self.assertIn("runner process environment is not readable", output)
        finally:
            subprocess.run([sudo, "-n", "userdel", username], check=True,
                           capture_output=True, text=True)
            subprocess.run([sudo, "-n", "groupdel", username], check=False,
                           capture_output=True, text=True)

    def test_retried_probe_reclaims_its_sandbox_home_before_chmod(self):
        auto = self.autopilot()
        auto.ci_sandbox = True
        username = "nova" + pilot.hashlib.sha256(b"T1").hexdigest()[:12]
        account = mock.Mock(pw_shell="/usr/sbin/nologin", pw_uid=123456, pw_gid=123456)
        with mock.patch("pwd.getpwnam", return_value=account), \
             mock.patch.object(auto, "change_owner") as change_owner, \
             mock.patch.object(auto, "verify_process_isolation"), \
             mock.patch.object(pilot.os, "chmod") as chmod:
            auto.ensure_sandbox_user("T1")

        home = auto.workdir / "homes" / username
        self.assertEqual(change_owner.call_args_list[0].args,
                         (home, f"{os.getuid()}:{os.getgid()}"))
        self.assertEqual(change_owner.call_args_list[-1].args, (home, username))
        chmod.assert_called_once_with(home, 0o700)

    def test_one_model_probe_exception_does_not_abort_other_providers(self):
        auto = self.autopilot()
        auto.models.names = ["a/one", "b/two"]

        def probe(model, index, timeout):
            if model == "a/one":
                raise PermissionError("sandbox setup failed")
            return True, ""

        auto.probe = probe
        self.assertEqual(auto.usable_models(minimum=1), ["b/two"])

    def test_ci_sandbox_keeps_model_keys_out_of_sudo_environment_and_argv(self):
        with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "true", "PATH": "/usr/bin:/bin"}):
            with mock.patch.object(pilot.shutil, "which",
                                   side_effect=lambda name: "/usr/bin/sudo" if name == "sudo" else None):
                with mock.patch.object(pilot, "run", return_value=(0, "")) as mocked_run:
                    pilot.run_as_user(
                        [sys.executable, "-c", "pass"], self.repo,
                        {"OPENROUTER_API_KEY": "model-key-value"}, "nova123",
                    )

        command = mocked_run.call_args.args[0]
        launcher_env = mocked_run.call_args.kwargs["env"]
        payload = json.loads(mocked_run.call_args.kwargs["input_text"])
        self.assertEqual(command[:5], ["/usr/bin/sudo", "-n", "-u", "nova123", "--"])
        self.assertNotIn("model-key-value", repr(command))
        self.assertNotIn("model-key-value", repr(launcher_env))
        self.assertEqual(payload["env"]["OPENROUTER_API_KEY"], "model-key-value")
        self.assertEqual(payload["cmd"], [sys.executable, "-c", "pass"])
        self.assertIn("os.execvpe", command[-1])

    def test_a_hung_isolated_command_is_bounded_and_its_leftovers_killed(self):
        with mock.patch.dict(os.environ, {"GITHUB_ACTIONS": "true", "PATH": "/usr/bin:/bin"}):
            with mock.patch.object(pilot.shutil, "which", side_effect=lambda name: f"/usr/bin/{name}"):
                with mock.patch.object(pilot, "run", return_value=(124, "")) as mocked_run:
                    with mock.patch.object(pilot.subprocess, "run") as cleanup:
                        pilot.run_as_user([sys.executable, "-c", "pass"], self.repo, {},
                                          "nova123", timeout=180)

        command = mocked_run.call_args.args[0]
        self.assertEqual(command[5:8], ["timeout", "--kill-after=10", "180"])
        self.assertGreater(mocked_run.call_args.kwargs["timeout"], 180)
        self.assertEqual(cleanup.call_args.args[0],
                         ["/usr/bin/sudo", "-n", "/usr/bin/pkill", "-KILL", "-u", "nova123"])

    @unittest.skipUnless(os.name == "posix" and os.environ.get("GITHUB_ACTIONS") == "true",
                         "requires a GitHub-hosted Linux runner")
    def test_a_hung_command_of_another_user_really_stops(self):
        sudo = pilot.shutil.which("sudo")
        if not sudo or subprocess.run([sudo, "-n", "true"], capture_output=True).returncode:
            self.skipTest("sudo is unavailable")
        username = f"nova-hang-{os.getpid()}"
        subprocess.run([sudo, "-n", pilot.shutil.which("useradd"), "--system", "--no-create-home",
                        "--user-group", "--shell", "/usr/sbin/nologin", username],
                       check=True, capture_output=True)
        try:
            started = time.time()
            code, output = pilot.run_as_user(["sleep", "120"], Path(tempfile.gettempdir()),
                                             {"PATH": os.environ.get("PATH", os.defpath)},
                                             username, timeout=3)
            self.assertLess(time.time() - started, 45, output)
            self.assertEqual(code, 124, output)
        finally:
            subprocess.run([sudo, "-n", "userdel", username], check=True, capture_output=True)
            subprocess.run([sudo, "-n", "groupdel", username], check=False, capture_output=True)

    def test_setup_time_does_not_consume_the_work_budget(self):
        auto = self.autopilot(max_minutes=5)
        auto.deadline = time.time() - 1  # slow preflight and model probes used it all
        auto.run_all()
        self.assertEqual((auto.attempts, auto.merged), (1, 1))

    def test_ci_untrusted_execution_fails_closed_without_a_task_identity(self):
        auto = self.autopilot()
        auto.ci_sandbox = True
        with self.assertRaisesRegex(RuntimeError, "no isolated OS identity"):
            auto.run_untrusted("T1", [sys.executable, "-c", "pass"], self.repo, {})

    def test_gates_refuse_weakened_evidence(self):
        self.write("docs/changes/T1.md", "STATUS: complete\n")
        self.write("conformance/case.json", '{"changed": true}\n')
        (self.repo / "tests" / "test_lane.py").unlink()
        self.write(".github/workflows/x.yml", "on: push\n")
        problems = "\n".join(pilot.gate_changes(self.repo, TASK))
        for expected in ("existing conformance file changed", "test file deleted",
                         "forbidden path", "number of tests went down"):
            self.assertIn(expected, problems)

    def test_new_skip_is_refused(self):
        self.write("docs/changes/T1.md", "STATUS: complete\n")
        self.write("tests/test_lane.py",
                   "import unittest\n@unittest.skip('no')\ndef test_one():\n    pass\n"
                   "def test_two():\n    pass\n")
        self.assertEqual(pilot.gate_changes(self.repo, TASK), ["new skipped tests"])

    def test_malformed_final_status_line_is_refused(self):
        self.assertEqual(pilot.final_status("notes\nSTATUS: complete\n"), "complete")
        self.assertEqual(pilot.final_status("notes\nSTATUS: partial\n"), "partial")
        self.assertIsNone(pilot.final_status("STATUS: complete\n\n"))
        self.assertIsNone(pilot.final_status("STATUS: complete extra\n"))
        self.assertIsNone(pilot.final_status("STATUS: complete\ntrailing notes\n"))
        self.assertIsNone(pilot.final_status("STATUS: complete\r\n"))
        self.write("docs/changes/T1.md", "STATUS: complete\ntrailing notes\n")
        self.assertTrue(any("final line" in problem
                            for problem in pilot.gate_changes(self.repo, TASK)))

    def test_tasks_sharing_a_file_do_not_run_together(self):
        tasks = json.loads((ROOT / "tools" / "autopilot_tasks.json").read_text("utf-8"))["tasks"]
        chosen = pilot.ready_tasks(tasks, {}, {})
        for index, first in enumerate(chosen):
            for second in chosen[index + 1:]:
                self.assertFalse(pilot.overlaps(first, second), (first["id"], second["id"]))
        ids = {task["id"] for task in chosen}
        self.assertNotIn("DOCS", ids)
        self.assertNotIn("S6-1", ids)

    def test_models_rest_after_a_limit(self):
        now = [0]
        models = pilot.Models(["a/one", "b/two"], clock=lambda: now[0])
        models.rest("a/one", 60)
        self.assertEqual(models.pick(), "b/two")
        models.rest("b/two", 30)
        self.assertIsNone(models.pick())
        self.assertEqual(models.wait_seconds(), 30)
        now[0] = 45
        self.assertEqual(models.pick(), "b/two")
        models.rest("b/two", 100)
        self.assertEqual(models.wait_seconds(), 15)


class LocalChecksTest(unittest.TestCase):
    def test_dispatch_keeps_a_light_local_gate_and_checks_mode_the_full_one(self):
        light, full = pilot.default_checks("dispatch"), pilot.default_checks("checks")
        self.assertEqual(len(light), 2)  # unit tests + interpreter conformance
        self.assertEqual(light, full[:2])
        self.assertEqual(len(full), 4)   # plus the python and wasm backends


class ReferenceCopySecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.destination = self.root / "destination"
        (self.source / "Explorer" / "research").mkdir(parents=True)
        self.reference = self.source / "Explorer" / "research" / "reference.js"
        self.reference.write_text("const safe = true;\\n", "utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_copies_only_a_regular_reference_file(self):
        copied = pilot.copy_reference_file(
            self.source, self.destination, "Explorer/research/reference.js"
        )
        self.assertEqual(copied.read_text("utf-8"), "const safe = true;\\n")

    def test_rejects_traversal_and_absolute_reference_paths(self):
        for reference in (
            "../secret", "Explorer/../../secret", "/etc/passwd", "C:/secret",
            ".git/config", "Elsewhere/private.txt", "Explorer/research/\\x00secret",
        ):
            with self.subTest(reference=reference):
                with self.assertRaisesRegex(RuntimeError, "unsafe reference path"):
                    pilot.copy_reference_file(self.source, self.destination, reference)

    def test_rejects_symlinked_reference_even_when_it_resolves_outside(self):
        outside = self.root / "outside-secret.txt"
        outside.write_text("not for the agent", "utf-8")
        self.reference.unlink()
        self.reference.symlink_to(outside)
        with self.assertRaisesRegex(RuntimeError, "symlink"):
            pilot.copy_reference_file(
                self.source, self.destination, "Explorer/research/reference.js"
            )
        self.assertFalse((self.destination / "reference.js").exists())

    def test_rejects_oversized_reference_files(self):
        self.reference.write_bytes(b"x" * (pilot.MAX_REF_FILE_BYTES + 1))
        with self.assertRaisesRegex(RuntimeError, "exceeds"):
            pilot.copy_reference_file(
                self.source, self.destination, "Explorer/research/reference.js"
            )



class TaskRegistryResourceTests(unittest.TestCase):
    def test_registry_token_budget_runs_before_json_loads(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tasks.json"
            path.write_text('{"tasks":[{"id":"A"}]}', encoding="utf-8")
            with mock.patch.object(pilot, "MAX_TASK_REGISTRY_TOKENS", 5):
                with mock.patch.object(
                    pilot.json, "loads",
                    side_effect=AssertionError("json.loads must not run"),
                ):
                    with self.assertRaisesRegex(ValueError, "JSON token limit"):
                        pilot.load_task_document(path)

    def test_registry_preflight_ignores_escaped_string_contents_and_whitespace(self):
        value = 'quoted "text", separators: , : ] } [ { backslash ' + chr(92) + 'nline and tab' + chr(92) + 't'
        payload = json.dumps({"note": value}, indent=2)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "escaped.json"
            path.write_text(payload, encoding="utf-8")
            with mock.patch.object(pilot, "MAX_TASK_REGISTRY_TOKENS", 3):
                self.assertEqual(pilot.load_task_document(path), {"note": value})

    def test_registry_byte_limit_is_checked_before_unbounded_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "large.json"
            path.write_text('{"tasks":[]}', encoding="utf-8")
            with mock.patch.object(pilot, "MAX_TASK_REGISTRY_BYTES", 4):
                with self.assertRaisesRegex(ValueError, "exceeds 4 bytes"):
                    pilot.load_task_document(path)


    def test_registry_rejects_duplicate_json_object_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "duplicate.json"
            path.write_text('{"tasks":[],"tasks":[{"id":"hidden"}]}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate JSON object key"):
                pilot.load_task_document(path)


class TaskGraphValidationTests(unittest.TestCase):
    @staticmethod
    def tasks(first_id="T1"):
        return [
            {
                "id": first_id,
                "title": "code task",
                "details": "exercise task id validation",
                "owns": ["src/example.py"],
            },
            {
                "id": "DOCS",
                "title": "final docs task",
                "details": "final documentation task",
                "owns": ["docs/changes/index.md"],
                "deps": [first_id],
                "last": True,
            },
        ]

    def test_rejects_task_ids_that_are_not_safe_single_path_components(self):
        invalid_ids = (
            "../escape", "/tmp/escape", "C:\\temp\\escape",
            "nested/id", "nested\\id", "bad\x00id", "T1.", "CON", "nul", "COM1", "LPT9", "AUX.md",
            "x" * (pilot.MAX_TASK_ID_LENGTH + 1),
        )
        for task_id in invalid_ids:
            with self.subTest(task_id=repr(task_id)):
                with self.assertRaisesRegex(ValueError, "invalid id"):
                    pilot.validate_task_graph(self.tasks(task_id))

    def test_accepts_validated_task_ids_and_dependencies(self):
        tasks = self.tasks("S5-1")
        self.assertIs(pilot.validate_task_graph(tasks), tasks)



if __name__ == "__main__":
    unittest.main()
