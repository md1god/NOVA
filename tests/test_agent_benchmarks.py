import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCH_DIR = ROOT / "benchmarks" / "agent-benchmarks"
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

import agent_benchmarks as ab  # noqa: E402
from nova.agent_protocol import canonical_json_bytes  # noqa: E402
from nova.errors import ErrorCategory, ErrorCode, NovaError  # noqa: E402

DIGEST = "a" * 64


def load_fixture(name):
    return json.loads((BENCH_DIR / "fixtures" / name).read_text(encoding="utf-8"))


def simple_manifest(**overrides):
    base = {
        "benchmark_id": "synthetic-1",
        "description": "Synthetic test manifest.",
        "tasks": [{"taskId": "T1", "description": "Task one."}],
        "models": ["m1"],
        "replicates": 1,
    }
    base.update(overrides)
    return ab.make_manifest(**base)


def simple_trial(trial_id="trial-nova", arm="nova", **overrides):
    base = {
        "trial_id": trial_id,
        "task_id": "T1",
        "arm": arm,
        "model": "m1",
        "replicate": 1,
        "input_tokens": 10,
        "output_tokens": 5,
        "valid": True,
        "correct": True,
        "completed": True,
        "repair_attempts": 0,
        "output_digest": DIGEST,
    }
    base.update(overrides)
    return ab.make_trial(**base)


class ManifestTests(unittest.TestCase):
    def test_make_manifest_sorts_dedupes_and_digests(self):
        manifest = ab.make_manifest(
            "bench-1",
            "Benchmark description.",
            [
                {"taskId": "B", "description": "Second task."},
                {"taskId": "A", "description": "First task."},
            ],
            ["zeta/model", "alpha/model", "zeta/model"],
            3,
        )
        self.assertEqual(manifest["format"], ab.MANIFEST_FORMAT)
        self.assertEqual([t["taskId"] for t in manifest["tasks"]], ["A", "B"])
        self.assertEqual(manifest["models"], ["alpha/model", "zeta/model"])
        self.assertEqual(manifest["replicates"], 3)
        self.assertEqual(ab.validate_manifest(manifest), manifest)
        digest = ab.manifest_digest(manifest)
        self.assertEqual(len(digest), 64)
        self.assertEqual(digest, hashlib.sha256(canonical_json_bytes(manifest)).hexdigest())
        copy_of = ab.validate_manifest(manifest)
        copy_of["tasks"][0]["description"] = "Changed."
        self.assertEqual(manifest["tasks"][0]["description"], "First task.")
        reordered = ab.make_manifest(
            "bench-1",
            "Benchmark description.",
            [
                {"taskId": "A", "description": "First task."},
                {"taskId": "B", "description": "Second task."},
            ],
            ["alpha/model", "zeta/model"],
            3,
        )
        self.assertEqual(ab.manifest_digest(reordered), digest)
        changed = simple_manifest(replicates=2)
        self.assertNotEqual(ab.manifest_digest(changed), ab.manifest_digest(simple_manifest()))

    def test_manifest_validation_rejects_bad_shapes(self):
        base = simple_manifest()
        with self.assertRaises(NovaError) as ctx:
            ab.validate_manifest([])
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)
        self.assertEqual(ctx.exception.category, ErrorCategory.VALIDATION)
        mutations = [
            {"format": "nova.agent-benchmark/9.9"},
            {"benchmarkId": ""},
            {"benchmarkId": "bad id"},
            {"benchmarkId": "x" * 65},
            {"benchmarkId": 4},
            {"description": ""},
            {"description": "x" * 2001},
            {"description": 4},
            {"tasks": []},
            {"tasks": "not a list"},
            {"tasks": [{"taskId": "T1", "description": "ok", "extra": 1}]},
            {"tasks": [{"taskId": "T1"}]},
            {"tasks": [{"taskId": "bad id", "description": "ok"}]},
            {"tasks": [{"taskId": "T1", "description": ""}]},
            {"tasks": [{"taskId": "T1", "description": "x" * 501}]},
            {"models": []},
            {"models": ["bad model"]},
            {"models": ["m1", "m1"]},
            {"models": ["m2", "m1"]},
            {"models": ["m1", "m1"]},
            {"models": ["m"] * 9},
            {"models": [1]},
            {"replicates": 0},
            {"replicates": 21},
            {"replicates": True},
            {"replicates": "1"},
        ]
        for mutation in mutations:
            candidate = copy.deepcopy(base)
            candidate.update(mutation)
            if "tasks" in mutation and mutation["tasks"] and mutation["tasks"] != "not a list":
                if isinstance(mutation["tasks"], list):
                    task_ids = [t.get("taskId") for t in mutation["tasks"] if isinstance(t, dict)]
                    if len(set(task_ids)) != len(task_ids):
                        continue
            with self.assertRaises(NovaError, msg=str(mutation)):
                ab.validate_manifest(candidate)
        many_tasks = [{"taskId": f"T{i:03d}", "description": "x"} for i in range(101)]
        with self.assertRaises(NovaError):
            ab.validate_manifest({**base, "tasks": many_tasks})
        duplicate = copy.deepcopy(base)
        duplicate["tasks"] = [
            {"taskId": "T1", "description": "a"},
            {"taskId": "T1", "description": "b"},
        ]
        with self.assertRaises(NovaError):
            ab.validate_manifest(duplicate)
        unsorted = copy.deepcopy(base)
        unsorted["tasks"] = [
            {"taskId": "T2", "description": "b"},
            {"taskId": "T1", "description": "a"},
        ]
        with self.assertRaises(NovaError):
            ab.validate_manifest(unsorted)
        with self.assertRaises(NovaError):
            ab.make_manifest("b", "d", "not-a-list", ["m"], 1)
        with self.assertRaises(NovaError):
            ab.make_manifest("b", "d", [{"taskId": "T1", "description": "x"}], "not-a-list", 1)
        with self.assertRaises(NovaError):
            ab.make_manifest("b", "d", [{"taskId": "T1", "description": "x"}], [1], 1)
        with self.assertRaises(NovaError):
            ab.make_manifest("b", "d", ["not-a-dict"], ["m"], 1)


class TrialTests(unittest.TestCase):
    def test_make_trial_and_defensive_copy(self):
        trial = simple_trial()
        self.assertEqual(trial["format"], ab.TRIAL_FORMAT)
        self.assertEqual(trial["tokens"], {"input": 10, "output": 5})
        self.assertEqual(ab.validate_trial(trial), trial)
        copy_of = ab.validate_trial(trial)
        copy_of["tokens"]["input"] = 999
        self.assertEqual(trial["tokens"]["input"], 10)
        zero = simple_trial(
            "zero",
            arm="source",
            input_tokens=0,
            output_tokens=0,
            valid=False,
            correct=False,
            completed=False,
            repair_attempts=ab.MAX_REPAIR_ATTEMPTS,
            output_digest="0" * 64,
        )
        self.assertEqual(zero["tokens"]["input"], 0)
        self.assertEqual(zero["repairAttempts"], ab.MAX_REPAIR_ATTEMPTS)

    def test_trial_validation_rejects_invalid_records(self):
        base = simple_trial()
        with self.assertRaises(NovaError):
            ab.validate_trial([])
        for mutation in (
            {"format": "nova.agent-benchmark-trial/9.9"},
            {"trialId": "bad id"},
            {"trialId": ""},
            {"taskId": 7},
            {"arm": "other"},
            {"arm": None},
            {"model": "bad model"},
            {"replicate": 0},
            {"replicate": 21},
            {"replicate": True},
            {"tokens": {"input": 1}},
            {"tokens": {"input": 1, "output": 2, "extra": 3}},
            {"tokens": {"input": -1, "output": 2}},
            {"tokens": {"input": True, "output": 2}},
            {"tokens": {"input": 1, "output": 10**12 + 1}},
            {"tokens": "not a dict"},
            {"valid": 1},
            {"correct": 1},
            {"completed": 1},
            {"valid": False, "correct": True, "completed": False},
            {"valid": False, "correct": False, "completed": True},
            {"valid": True, "correct": False, "completed": True},
            {"repairAttempts": -1},
            {"repairAttempts": 1001},
            {"repairAttempts": True},
            {"outputDigest": "A" * 64},
            {"outputDigest": "abc"},
        ):
            candidate = copy.deepcopy(base)
            candidate.update(mutation)
            with self.assertRaises(NovaError, msg=str(mutation)):
                ab.validate_trial(candidate)
        for key in ("tokens", "format"):
            candidate = copy.deepcopy(base)
            candidate.pop(key)
            with self.assertRaises(NovaError):
                ab.validate_trial(candidate)
        candidate = copy.deepcopy(base)
        candidate["extra"] = 1
        with self.assertRaises(NovaError):
            ab.validate_trial(candidate)


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.manifest = load_fixture("sample_manifest.json")
        self.trials = load_fixture("sample_trials.json")

    def test_fixture_metrics_and_baseline_comparison(self):
        report = ab.evaluate_benchmark(self.manifest, self.trials)
        self.assertEqual(report["format"], ab.REPORT_FORMAT)
        self.assertEqual(report["benchmarkId"], "sample-synthetic")
        self.assertEqual(report["manifestDigest"], ab.manifest_digest(self.manifest))
        self.assertEqual(report["trialCount"], 8)
        nova = report["arms"]["nova"]
        source = report["arms"]["source"]
        self.assertEqual(nova["trialCount"], 4)
        self.assertEqual(nova["tokenCost"], {"input": 450, "output": 80, "total": 530, "meanPerTrial": 132.5})
        self.assertEqual(nova["validity"], {"valid": 3, "total": 4, "rate": 0.75})
        self.assertEqual(nova["correctness"], {"correct": 2, "total": 4, "rate": 0.5})
        self.assertEqual(nova["completion"], {"completed": 2, "total": 4, "rate": 0.5})
        self.assertEqual(
            nova["repair"],
            {
                "trialsWithRepair": 2,
                "total": 4,
                "rate": 0.5,
                "attemptsTotal": 3,
                "meanAttempts": 0.75,
                "successRate": 0.0,
            },
        )
        self.assertEqual(source["tokenCost"], {"input": 840, "output": 160, "total": 1000, "meanPerTrial": 250.0})
        self.assertEqual(source["validity"], {"valid": 4, "total": 4, "rate": 1.0})
        self.assertEqual(source["correctness"], {"correct": 4, "total": 4, "rate": 1.0})
        self.assertEqual(source["completion"], {"completed": 4, "total": 4, "rate": 1.0})
        self.assertEqual(
            source["repair"],
            {
                "trialsWithRepair": 1,
                "total": 4,
                "rate": 0.25,
                "attemptsTotal": 1,
                "meanAttempts": 0.25,
                "successRate": 1.0,
            },
        )
        comparison = report["baselineComparison"]
        self.assertEqual(comparison["baselineArm"], "source")
        self.assertEqual(comparison["candidateArm"], "nova")
        self.assertEqual(comparison["pairs"], 4)
        self.assertEqual(comparison["tokenSavingsFraction"], 0.47)
        self.assertEqual(
            comparison["deltas"],
            {
                "tokenCostTotal": -470,
                "tokenCostMeanPerTrial": -117.5,
                "validityRate": -0.25,
                "correctnessRate": -0.5,
                "completionRate": -0.5,
                "repairRate": 0.25,
                "meanRepairAttempts": 0.5,
            },
        )
        self.assertEqual(
            comparison["pairedOutcomes"],
            {
                "tokensLower": 4,
                "tokensHigher": 0,
                "tokensEqual": 0,
                "validityBetter": 0,
                "validityWorse": 1,
                "validityEqual": 3,
                "correctnessBetter": 0,
                "correctnessWorse": 2,
                "correctnessEqual": 2,
                "completionBetter": 0,
                "completionWorse": 2,
                "completionEqual": 2,
                "repairFewer": 0,
                "repairMore": 2,
                "repairEqual": 2,
            },
        )
        self.assertEqual(
            report["perTask"],
            [
                {
                    "taskId": "T1",
                    "nova": {"trials": 2, "completed": 1, "totalTokens": 300, "repaired": 1},
                    "source": {"trials": 2, "completed": 2, "totalTokens": 600, "repaired": 0},
                },
                {
                    "taskId": "T2",
                    "nova": {"trials": 2, "completed": 1, "totalTokens": 230, "repaired": 1},
                    "source": {"trials": 2, "completed": 2, "totalTokens": 400, "repaired": 1},
                },
            ],
        )
        self.assertFalse(report["authenticated"])
        self.assertFalse(report["formal_proof"])
        self.assertEqual(len(report["limitations"]), len(ab.LIMITATIONS))
        self.assertTrue(any("not signatures" in line for line in report["limitations"]))
        body = {key: value for key, value in report.items() if key != "digest"}
        self.assertEqual(report["digest"], hashlib.sha256(canonical_json_bytes(body)).hexdigest())
        self.assertEqual(json.loads(json.dumps(report)), report)
        self.assertEqual(ab.validate_report(report, self.manifest), report)

    def test_input_order_independence_and_report_validation(self):
        report = ab.evaluate_benchmark(self.manifest, self.trials)
        reversed_report = ab.evaluate_benchmark(self.manifest, list(reversed(self.trials)))
        self.assertEqual(reversed_report, report)
        tampered = copy.deepcopy(report)
        tampered["arms"]["nova"]["completion"]["rate"] = 1.0
        with self.assertRaises(NovaError) as ctx:
            ab.validate_report(tampered)
        self.assertIn("digest", str(ctx.exception))
        for mutate in (
            lambda r: r.update(extra=1),
            lambda r: r.pop("limitations"),
            lambda r: r.update(format="nova.agent-benchmark-report/9.9"),
            lambda r: r.update(benchmarkId="bad id"),
            lambda r: r.update(manifestDigest="nothex"),
            lambda r: r.update(digest="0" * 64),
            lambda r: r.update(digest=3),
        ):
            candidate = copy.deepcopy(report)
            mutate(candidate)
            with self.assertRaises(NovaError):
                ab.validate_report(candidate)
        other = simple_manifest(benchmark_id="other")
        with self.assertRaises(NovaError):
            ab.validate_report(report, other)
        modified_manifest = copy.deepcopy(self.manifest)
        modified_manifest["description"] = "Changed description."
        with self.assertRaises(NovaError):
            ab.validate_report(report, modified_manifest)
        with self.assertRaises(NovaError):
            ab.validate_report(report, {"format": "bad"})

    def test_incomplete_duplicate_and_foreign_trials_fail_closed(self):
        def violations(mutator):
            trials = copy.deepcopy(self.trials)
            mutator(trials)
            with self.assertRaises(NovaError) as ctx:
                ab.evaluate_benchmark(self.manifest, trials)
            self.assertEqual(ctx.exception.code, ErrorCode.PRECONDITION_FAILED)
            self.assertEqual(ctx.exception.category, ErrorCategory.EXECUTION)
            return ctx.exception.payload["violations"]

        issues = violations(lambda trials: trials.pop())
        self.assertTrue(any("missing matrix cell" in item for item in issues))
        issues = violations(lambda trials: trials.append(copy.deepcopy(trials[0])))
        self.assertTrue(any("duplicate trialId" in item for item in issues))
        self.assertTrue(any("duplicate matrix cell" in item for item in issues))
        issues = violations(lambda trials: trials[0].update(taskId="UNKNOWN"))
        self.assertTrue(any("unknown task" in item for item in issues))
        self.assertTrue(any("missing matrix cell" in item for item in issues))
        issues = violations(lambda trials: trials[0].update(model="unknown/model"))
        self.assertTrue(any("unknown model" in item for item in issues))
        issues = violations(lambda trials: trials[0].update(replicate=2))
        self.assertTrue(any("outside 1..1" in item for item in issues))
        self.assertTrue(any("missing matrix cell" in item for item in issues))
        many = [copy.deepcopy(self.trials[0]) for _ in range(ab.MAX_TRIALS + 1)]
        with self.assertRaises(NovaError) as ctx:
            ab.evaluate_benchmark(self.manifest, many)
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)
        with self.assertRaises(NovaError) as ctx:
            ab.evaluate_benchmark(self.manifest, "not a list")
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)
        with self.assertRaises(NovaError) as ctx:
            ab.evaluate_benchmark({"format": "bad"}, self.trials)
        self.assertEqual(ctx.exception.code, ErrorCode.INVALID_INPUT)

    def test_zero_tokens_and_no_repairs(self):
        manifest = simple_manifest()
        trials = [
            simple_trial("t-nova", "nova", input_tokens=0, output_tokens=0),
            simple_trial("t-source", "source", input_tokens=0, output_tokens=0, completed=False, correct=False),
        ]
        report = ab.evaluate_benchmark(manifest, trials)
        self.assertEqual(report["arms"]["nova"]["tokenCost"]["meanPerTrial"], 0.0)
        self.assertEqual(report["arms"]["nova"]["repair"]["successRate"], 0.0)
        self.assertEqual(report["baselineComparison"]["tokenSavingsFraction"], 0.0)
        self.assertEqual(report["baselineComparison"]["pairedOutcomes"]["tokensEqual"], 1)
        self.assertEqual(report["baselineComparison"]["pairedOutcomes"]["completionBetter"], 1)
        self.assertEqual(report["baselineComparison"]["deltas"]["completionRate"], 1.0)
        repaired = [
            simple_trial("t-nova-r", "nova", repair_attempts=1),
            simple_trial("t-source-r", "source", repair_attempts=0),
        ]
        report2 = ab.evaluate_benchmark(manifest, repaired)
        self.assertEqual(report2["arms"]["nova"]["repair"]["successRate"], 1.0)
        self.assertEqual(report2["arms"]["nova"]["repair"]["rate"], 1.0)
        self.assertEqual(report2["baselineComparison"]["pairedOutcomes"]["repairMore"], 1)
        self.assertEqual(report2["baselineComparison"]["pairedOutcomes"]["repairFewer"], 0)
        self.assertEqual(report2["baselineComparison"]["pairedOutcomes"]["repairEqual"], 0)
        self.assertEqual(report2["baselineComparison"]["deltas"]["repairRate"], 1.0)

    def test_summary_and_limits(self):
        summary = ab.benchmark_summary()
        self.assertEqual(summary["manifest_format"], ab.MANIFEST_FORMAT)
        self.assertEqual(summary["trial_format"], ab.TRIAL_FORMAT)
        self.assertEqual(summary["report_format"], ab.REPORT_FORMAT)
        self.assertEqual(summary["arms"], {"candidate": "nova", "baseline": "source"})
        self.assertEqual(
            summary["metrics"],
            ["tokenCost", "validity", "correctness", "completion", "repair", "baselineComparison"],
        )
        self.assertEqual(summary["limits"]["max_tasks"], ab.MAX_TASKS)
        self.assertEqual(summary["limits"]["max_models"], ab.MAX_MODELS)
        self.assertEqual(summary["limits"]["max_replicates"], ab.MAX_REPLICATES)
        self.assertEqual(summary["limits"]["max_trials"], ab.MAX_TRIALS)
        self.assertEqual(json.loads(json.dumps(summary)), summary)
        tasks = [{"taskId": f"T{i:03d}", "description": "x"} for i in range(ab.MAX_TASKS)]
        models = [f"m{i}" for i in range(ab.MAX_MODELS)]
        manifest = ab.make_manifest("max", "max sizes", tasks, models, ab.MAX_REPLICATES)
        self.assertEqual(len(manifest["tasks"]), ab.MAX_TASKS)
        self.assertEqual(len(manifest["models"]), ab.MAX_MODELS)
        with self.assertRaises(NovaError):
            ab.make_manifest("over", "too many", tasks + [{"taskId": "T999", "description": "x"}], models, 1)
        with self.assertRaises(NovaError):
            ab.make_manifest("over", "too many", tasks, models + ["m-extra"], 1)
        with self.assertRaises(NovaError):
            ab.make_manifest("over", "too many", tasks, models, ab.MAX_REPLICATES + 1)


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(BENCH_DIR / "run_benchmark.py"), *args],
            capture_output=True,
            text=True,
            cwd=str(ROOT),
            timeout=60,
        )

    def test_cli_reports_fixture_to_stdout_and_file(self):
        expected = ab.evaluate_benchmark(
            load_fixture("sample_manifest.json"), load_fixture("sample_trials.json")
        )
        proc = self.run_cli(
            "--manifest", str(BENCH_DIR / "fixtures" / "sample_manifest.json"),
            "--trials", str(BENCH_DIR / "fixtures" / "sample_trials.json"),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout), expected)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "report.json"
            proc = self.run_cli(
                "--manifest", str(BENCH_DIR / "fixtures" / "sample_manifest.json"),
                "--trials", str(BENCH_DIR / "fixtures" / "sample_trials.json"),
                "--out", str(out),
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stdout, "")
            self.assertEqual(json.loads(out.read_text(encoding="utf-8")), expected)

    def test_cli_rejects_incomplete_matrix_and_malformed_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            trials = load_fixture("sample_trials.json")
            incomplete = tmp_path / "incomplete.json"
            incomplete.write_text(json.dumps(trials[:-1]), encoding="utf-8")
            proc = self.run_cli(
                "--manifest", str(BENCH_DIR / "fixtures" / "sample_manifest.json"),
                "--trials", str(incomplete),
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("missing matrix cell", proc.stderr)
            duplicate = tmp_path / "duplicate.json"
            duplicate.write_text('{"a": 1, "a": 2}', encoding="utf-8")
            proc = self.run_cli(
                "--manifest", str(duplicate),
                "--trials", str(BENCH_DIR / "fixtures" / "sample_trials.json"),
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("duplicate JSON key", proc.stderr)
            nan = tmp_path / "nan.json"
            nan.write_text('{"a": NaN}', encoding="utf-8")
            proc = self.run_cli("--manifest", str(nan), "--trials", str(incomplete))
            self.assertEqual(proc.returncode, 2)
            self.assertIn("non-finite", proc.stderr)
            broken = tmp_path / "broken.json"
            broken.write_text("{", encoding="utf-8")
            proc = self.run_cli("--manifest", str(broken), "--trials", str(incomplete))
            self.assertEqual(proc.returncode, 2)
            proc = self.run_cli("--manifest", str(tmp_path / "missing.json"), "--trials", str(incomplete))
            self.assertEqual(proc.returncode, 2)
            proc = self.run_cli("--manifest", str(incomplete))
            self.assertNotEqual(proc.returncode, 0)


if __name__ == "__main__":
    unittest.main()
