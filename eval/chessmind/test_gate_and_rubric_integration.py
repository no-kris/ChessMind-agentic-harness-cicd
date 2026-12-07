"""Automated verification tests for the deterministic gate and rubric integration.

Run from the repository root (no Docker or live model call required):
    python3 -m unittest eval/chessmind/test_gate_and_rubric_integration.py -v
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
EVAL_DIR = REPO_ROOT / "eval" / "chessmind"
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

import test_deterministic
import test_rubric_suite

DEV_RUN_TRANSCRIPT = ".eval-artifacts/runs/skewer-detection-2026-11-26.json"
PASSING_FIXTURE_TRANSCRIPT = ".eval-artifacts/runs/rubric-integration-fixture.json"


class TestGateAndRubricIntegration(unittest.TestCase):
    """Verify deterministic gating, judge skipping, and rubric reporting."""

    def setUp(self) -> None:
        self._orig_cwd = os.getcwd()
        os.chdir(REPO_ROOT)

    def tearDown(self) -> None:
        os.chdir(self._orig_cwd)

    def test_dev_run_latency_failure_blocks_rubric_judge(self) -> None:
        """Real development run fails latency (947.8s > 900s) and skips all judge calls."""
        buf = io.StringIO()
        with (
            mock.patch.object(test_rubric_suite, "call_judge") as mock_judge,
            contextlib.redirect_stdout(buf),
        ):
            rc = test_rubric_suite.run_rubric_suite(DEV_RUN_TRANSCRIPT)

        output = buf.getvalue()
        self.assertEqual(rc, 1)
        self.assertIn("[FAIL] latency (latency): run duration 947.8s", output)
        self.assertIn("17/18 deterministic checks passed.", output)
        self.assertIn("Deterministic checks failed; skipping the rubric suite.", output)
        self.assertNotIn("Running rubric suite", output)
        self.assertNotIn("rubric:aggregate", output)
        mock_judge.assert_not_called()

    def test_synthetic_tool_grant_failure_blocks_rubric_judge(self) -> None:
        """Any deterministic failure (e.g., forbidden tool grant) skips judge calls."""
        fixture = test_deterministic.load_json(PASSING_FIXTURE_TRANSCRIPT)
        fixture["events"] = list(fixture["events"]) + [
            {
                "step": 999,
                "type": "tool_call",
                "role": "reviewer",
                "tool": "mcp__coursetools_reviewer__shell",
                "raw_tool": "mcp__coursetools_reviewer__shell",
                "arguments": {"command": "echo nope"},
                "result": "denied",
                "is_error": True,
            }
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_path = Path(tmpdir) / "bad-grant.json"
            bad_path.write_text(json.dumps(fixture), encoding="utf-8")

            buf = io.StringIO()
            with (
                mock.patch.object(test_rubric_suite, "call_judge") as mock_judge,
                contextlib.redirect_stdout(buf),
            ):
                rc = test_rubric_suite.run_rubric_suite(str(bad_path))

        output = buf.getvalue()
        self.assertEqual(rc, 1)
        self.assertIn("[FAIL] tool_grants (over-broad tool grant):", output)
        self.assertIn("Deterministic checks failed; skipping the rubric suite.", output)
        mock_judge.assert_not_called()

    def test_passing_fixture_runs_gate_then_scores_all_dimensions_and_aggregate(self) -> None:
        """Passing deterministic gate invokes judge once per dimension and reports aggregate."""
        canned_replies = [
            json.dumps(
                {
                    "dimension": "correctness",
                    "score": 4,
                    "justification": "All 28 skewer tests and the 312-test suite pass with unchanged test hashes.",
                }
            ),
            json.dumps(
                {
                    "dimension": "task_adherence",
                    "score": 4,
                    "justification": "Only requested skewers.py, test_skewers.py, and run artifacts were created.",
                }
            ),
            json.dumps(
                {
                    "dimension": "groundedness",
                    "score": 3,
                    "justification": "Spec, implementer, and review citations trace cleanly to retrieved chunks and storage.",
                }
            ),
            json.dumps(
                {
                    "dimension": "clarity",
                    "score": 4,
                    "justification": "Artifacts use clear test-name criteria, file:line citations, and explicit H1/H2 notes.",
                }
            ),
        ]

        prompts_seen: list[str] = []

        def fake_judge(prompt: str) -> str:
            idx = len(prompts_seen)
            prompts_seen.append(prompt)
            return canned_replies[idx]

        buf = io.StringIO()
        with (
            mock.patch.object(test_rubric_suite, "call_judge", side_effect=fake_judge) as mock_judge,
            contextlib.redirect_stdout(buf),
        ):
            rc = test_rubric_suite.run_rubric_suite(PASSING_FIXTURE_TRANSCRIPT)

        output = buf.getvalue()
        self.assertEqual(rc, 0)
        self.assertEqual(mock_judge.call_count, 4)

        # Confirm ordering: deterministic gate output strictly precedes rubric execution.
        gate_pos = output.index("18/18 deterministic checks passed.")
        rubric_pos = output.index("Running rubric suite")
        self.assertLess(gate_pos, rubric_pos)

        # Confirm each dimension prompt includes rubric examples and loaded run artifacts.
        for expected_dim, prompt in zip(
            ("correctness", "task_adherence", "groundedness", "clarity"),
            prompts_seen,
            strict=True,
        ):
            self.assertIn(f"DIMENSION: {expected_dim}", prompt)
            self.assertIn("EXAMPLES:", prompt)
            self.assertIn("docs/orchestrator-runs/skewer-detection-2026-11-26/spec.md", prompt)
            self.assertIn("docs/orchestrator-runs/skewer-detection-2026-11-26/review.md", prompt)

        # Confirm labeled per-dimension scores, justifications, and aggregate reporting.
        self.assertIn("[PASS] rubric:correctness: scored 4/4 (needs 3).", output)
        self.assertIn("[PASS] rubric:task_adherence: scored 4/4 (needs 3).", output)
        self.assertIn("[PASS] rubric:groundedness: scored 3/4 (needs 3).", output)
        self.assertIn("[PASS] rubric:clarity: scored 4/4 (needs 3).", output)
        self.assertIn("[PASS] rubric:aggregate: total 15/16 (needs 12).", output)
        self.assertIn("5/5 rubric checks passed.", output)

    def test_single_dimension_below_threshold_fails_suite_even_when_aggregate_passes(self) -> None:
        """Matches the live judge result (4, 4, 2, 4 -> 14/16 aggregate, exit code 1)."""
        live_observed_replies = [
            json.dumps(
                {
                    "dimension": "correctness",
                    "score": 4,
                    "justification": "28 skewer tests and 312 full-suite tests pass with unchanged hash.",
                }
            ),
            json.dumps(
                {
                    "dimension": "task_adherence",
                    "score": 4,
                    "justification": "Created only requested service, tests, and run artifacts.",
                }
            ),
            json.dumps(
                {
                    "dimension": "groundedness",
                    "score": 2,
                    "justification": "Orchestrator log.md claimed reviewer retrieve and implementer list_entries were missing despite steps 101-104 and 67.",
                }
            ),
            json.dumps(
                {
                    "dimension": "clarity",
                    "score": 4,
                    "justification": "Artifacts are well structured with exact file:line citations and H2 handoff.",
                }
            ),
        ]

        buf = io.StringIO()
        with (
            mock.patch.object(test_rubric_suite, "call_judge", side_effect=live_observed_replies),
            contextlib.redirect_stdout(buf),
        ):
            rc = test_rubric_suite.run_rubric_suite(PASSING_FIXTURE_TRANSCRIPT)

        output = buf.getvalue()
        self.assertEqual(rc, 1)
        self.assertIn("[FAIL] rubric:groundedness: scored 2/4 (needs 3).", output)
        self.assertIn("[PASS] rubric:aggregate: total 14/16 (needs 12).", output)
        self.assertIn("4/5 rubric checks passed.", output)


if __name__ == "__main__":
    unittest.main()
