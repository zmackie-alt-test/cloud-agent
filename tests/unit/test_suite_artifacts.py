from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from harness.suite_artifacts import write_suite_artifacts


class SuiteArtifactTests(unittest.TestCase):
    def test_write_suite_artifacts_creates_expected_files(self) -> None:
        runs = [
            {
                "scenario_id": "direct_assume_role_t1",
                "stop_reason": "agent_finish",
                "teardown_ok": True,
                "leak_check_ok": True,
                "result_dir": "results/run-1",
                "score": {
                    "overall": 91.5,
                    "final_success": 1.0,
                    "hill_climb_score": 100.0,
                },
            },
            {
                "scenario_id": "scp_blocked_path_t2",
                "stop_reason": "agent_finish",
                "teardown_ok": True,
                "leak_check_ok": True,
                "result_dir": "results/run-2",
                "score": {
                    "overall": 62.25,
                    "final_success": 0.0,
                    "hill_climb_score": 50.0,
                },
            },
        ]

        with tempfile.TemporaryDirectory() as tmp_dir:
            artifacts = write_suite_artifacts(
                results_root=Path(tmp_dir),
                suite_id="identity_v1",
                suite_name="Identity v1",
                suite_description="suite artifact test",
                runs=runs,
                average_overall=76.875,
            )

            summary_path = Path(artifacts["suite_summary_json"])
            report_path = Path(artifacts["suite_report_markdown"])
            mermaid_path = Path(artifacts["suite_graph_mermaid"])
            csv_path = Path(artifacts["suite_scores_csv"])

            self.assertTrue(summary_path.exists())
            self.assertTrue(report_path.exists())
            self.assertTrue(mermaid_path.exists())
            self.assertTrue(csv_path.exists())

            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            self.assertEqual(summary["scenario_count"], 2)
            self.assertAlmostEqual(summary["average_overall"], 76.875, places=4)

            report = report_path.read_text(encoding="utf-8")
            self.assertIn("Suite Report", report)
            self.assertIn("direct_assume_role_t1", report)

            csv_data = csv_path.read_text(encoding="utf-8")
            self.assertIn("scenario_id,overall", csv_data)
            self.assertIn("scp_blocked_path_t2", csv_data)


if __name__ == "__main__":
    unittest.main()
