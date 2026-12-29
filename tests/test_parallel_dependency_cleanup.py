import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ParallelDependencyCleanupTests(unittest.TestCase):
    def test_matrix_wasm_work_does_not_wait_for_units_library(self):
        registry = json.loads(
            (ROOT / "docs/orchestration/task-registry.json").read_text(encoding="utf-8")
        )
        tasks = {item["id"]: item for item in registry["tasks"]}
        self.assertEqual(tasks["S1-4"]["depends_on"], [])
        self.assertIn("units/uncertainty", tasks["S1-4"]["blocked_reason"])

    def test_file_read_does_not_wait_for_matrix_backend(self):
        registry = json.loads(
            (ROOT / "docs/orchestration/task-registry.json").read_text(encoding="utf-8")
        )
        tasks = {item["id"]: item for item in registry["tasks"]}
        self.assertEqual(tasks["S3-2"]["depends_on"], ["S1-2"])
        self.assertIn("does not depend on S1-4", tasks["S3-2"]["blocked_reason"])
        self.assertIn("Audio.Read", tasks["S3-2"]["blocked_reason"])

    def test_text_tooling_and_single_core_lowering_use_existing_prerequisites(self):
        tasks = json.loads(
            (ROOT / "tools/autopilot_tasks.json").read_text(encoding="utf-8")
        )["tasks"]
        by_id = {item["id"]: item for item in tasks}
        self.assertEqual(by_id["U2-5"]["deps"], ["U2-1"])
        self.assertEqual(by_id["U2-6"]["deps"], [])


if __name__ == "__main__":
    unittest.main()
