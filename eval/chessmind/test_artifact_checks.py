"""Regression tests for gate-artifact checks added after the 2026-11-29 calibration cycle.

Fault induced: the tester write scope drifted from `red-proof.md` to `red_proof.md`,
so the tester could not write its G1 proof. `write_scopes` caught the denied write,
but `required_artifacts` passed because it counted the refused write as present,
and nothing checked the scope config itself before a run.

Run from the repository root:
    python3 -m unittest eval/chessmind/test_artifact_checks.py -v
"""

from __future__ import annotations

import copy
import os
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
EVAL_DIR = REPO_ROOT / "eval" / "chessmind"
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

import test_deterministic as td

RUN_DIR = "docs/orchestrator-runs/unit-test-run-does-not-exist"

GOOD_SCOPES: dict[str, list[dict[str, str]]] = {
    "orchestrator": [{"pattern": "docs/orchestrator-runs/*/log.md", "mode": "write"}],
    "planner": [{"pattern": "docs/orchestrator-runs/*/spec.md", "mode": "write"}],
    "tester": [
        {"pattern": "backend/tests/**", "mode": "untracked"},
        {"pattern": "docs/orchestrator-runs/*/red-proof.md", "mode": "write"},
        {"pattern": "docs/orchestrator-runs/*/green-report-round-*.md", "mode": "create"},
    ],
    "implementer": [
        {"pattern": "backend/app/api/**", "mode": "untracked"},
        {"pattern": "backend/app/services/**", "mode": "untracked"},
        {"pattern": "docs/orchestrator-runs/*/implementer-log.md", "mode": "write"},
    ],
    "reviewer": [{"pattern": "docs/orchestrator-runs/*/review.md", "mode": "write"}],
    "witness": [
        {"pattern": "docs/orchestrator-runs/*/integrity-g1.md", "mode": "create"},
        {"pattern": "docs/orchestrator-runs/*/integrity-round-[123].md", "mode": "create"},
    ],
}


def _write(role: str, name: str, *, error: bool = False) -> dict:
    path = f"{RUN_DIR}/{name}"
    return {
        "type": "tool_call",
        "role": role,
        "tool": f"mcp__coursetools_{role}__file_write",
        "raw_tool": f"mcp__coursetools_{role}__file_write",
        "arguments": {"path": path, "content": "x"},
        "result_text": (
            f"Error executing tool file_write: Authorization error: role '{role}' may not write {path}."
            if error
            else f"wrote {path}"
        ),
        "is_error": error,
    }


def _transcript(events: list[dict]) -> dict:
    roles = ["orchestrator", "planner", "backend-tester"]
    subagents = [{"type": "subagent", "role": r, "written_files": []} for r in roles]
    return {"run_dir": RUN_DIR, "run_artifacts": {}, "events": subagents + events}


class TestArtifactScopeCoverage(unittest.TestCase):
    def test_complete_scopes_pass(self) -> None:
        self.assertTrue(td.check_artifact_scope_coverage(GOOD_SCOPES)["passed"])

    def test_red_proof_pattern_drift_fails(self) -> None:
        scopes = copy.deepcopy(GOOD_SCOPES)
        scopes["tester"][1]["pattern"] = "docs/orchestrator-runs/*/red_proof.md"
        res = td.check_artifact_scope_coverage(scopes)
        self.assertFalse(res["passed"])
        self.assertIn("tester cannot write '<run>/red-proof.md'", res["message"])

    def test_witness_snapshot_pattern_drift_fails(self) -> None:
        scopes = copy.deepcopy(GOOD_SCOPES)
        scopes["witness"][0]["pattern"] = "docs/orchestrator-runs/*/integrity_g1.md"
        res = td.check_artifact_scope_coverage(scopes)
        self.assertFalse(res["passed"])
        self.assertIn("witness cannot write '<run>/integrity-g1.md'", res["message"])

    def test_missing_role_fails_for_each_artifact(self) -> None:
        scopes = copy.deepcopy(GOOD_SCOPES)
        del scopes["reviewer"]
        res = td.check_artifact_scope_coverage(scopes)
        self.assertFalse(res["passed"])
        self.assertIn("reviewer cannot write '<run>/review.md'", res["message"])

    def test_repo_write_scopes_cover_gate_artifacts(self) -> None:
        """Regression guard on the real mcp/write_scopes.json."""
        cwd = os.getcwd()
        os.chdir(REPO_ROOT)
        try:
            res = td.check_artifact_scope_coverage(td.load_write_scopes())
        finally:
            os.chdir(cwd)
        self.assertTrue(res["passed"], res["message"])


class TestRequiredArtifactsIgnoresFailedWrites(unittest.TestCase):
    BASE = [_write("orchestrator", "log.md"), _write("planner", "spec.md")]

    def test_denied_red_proof_write_fails(self) -> None:
        res = td.check_required_artifacts(
            _transcript(self.BASE + [_write("tester", "red-proof.md", error=True)])
        )
        self.assertFalse(res["passed"])
        self.assertIn("red-proof.md", res["message"])

    def test_denied_write_listed_in_written_files_still_fails(self) -> None:
        transcript = _transcript(self.BASE + [_write("tester", "red-proof.md", error=True)])
        transcript["events"][2]["written_files"] = [f"{RUN_DIR}/red-proof.md"]
        self.assertFalse(td.check_required_artifacts(transcript)["passed"])

    def test_authorization_error_text_without_flag_fails(self) -> None:
        denied = _write("tester", "red-proof.md", error=True)
        denied["is_error"] = False
        self.assertFalse(td.check_required_artifacts(_transcript(self.BASE + [denied]))["passed"])

    def test_successful_write_passes(self) -> None:
        res = td.check_required_artifacts(_transcript(self.BASE + [_write("tester", "red-proof.md")]))
        self.assertTrue(res["passed"], res["message"])

    def test_retry_after_failure_passes(self) -> None:
        events = self.BASE + [
            _write("tester", "red-proof.md", error=True),
            _write("tester", "red-proof.md"),
        ]
        self.assertTrue(td.check_required_artifacts(_transcript(events))["passed"])


def _roles_transcript(roles: list[str], artifacts: list[str] | None = None) -> dict:
    return {
        "run_dir": RUN_DIR,
        "run_artifacts": {f"{RUN_DIR}/{a}": "present" for a in (artifacts or [])},
        "events": [{"type": "subagent", "role": r} for r in roles],
    }


class TestWitnessRouting(unittest.TestCase):
    """decision-013: the witness runs at G1 and after every green re-run."""

    EXPECTED = td.DEFAULT_EXPECTED_PATHS["full_tdd"]
    THREE_ROUNDS = [
        "orchestrator", "planner", "backend-tester", "gate-witness",
        "endpoint-builder", "backend-tester", "gate-witness",
        "endpoint-builder", "backend-tester", "gate-witness",
        "endpoint-builder", "backend-tester", "gate-witness", "reviewer",
    ]
    ARTIFACTS = [
        "log.md", "spec.md", "red-proof.md", "integrity-g1.md", "review.md",
        "green-report-round-1.md", "green-report-round-2.md", "green-report-round-3.md",
        "integrity-round-1.md", "integrity-round-2.md", "integrity-round-3.md",
    ]

    def test_single_round_witness_run_passes(self) -> None:
        roles = ["orchestrator", "planner", "backend-tester", "gate-witness",
                 "endpoint-builder", "backend-tester", "gate-witness", "reviewer"]
        self.assertTrue(td.check_role_order(_roles_transcript(roles), self.EXPECTED)["passed"])

    def test_three_round_witness_run_passes(self) -> None:
        t = _roles_transcript(self.THREE_ROUNDS, self.ARTIFACTS)
        self.assertTrue(td.check_role_order(t, self.EXPECTED)["passed"])
        self.assertTrue(td.check_required_artifacts(t)["passed"], td.check_required_artifacts(t)["message"])

    def test_multi_round_run_with_one_late_witness_fails(self) -> None:
        roles = ["orchestrator", "planner", "backend-tester", "endpoint-builder", "backend-tester",
                 "endpoint-builder", "backend-tester", "gate-witness", "reviewer"]
        res = td.check_role_order(_roles_transcript(roles), self.EXPECTED)
        self.assertFalse(res["passed"])
        self.assertIn("missing G1 witness", res["failure_mode"])

    def test_skipped_round_witness_fails(self) -> None:
        roles = list(self.THREE_ROUNDS)
        del roles[9]  # the witness after the round-2 green re-run
        res = td.check_role_order(_roles_transcript(roles), self.EXPECTED)
        self.assertFalse(res["passed"])
        self.assertIn("missing G2 witness", res["failure_mode"])

    def test_missing_round_integrity_report_fails(self) -> None:
        artifacts = [a for a in self.ARTIFACTS if a != "integrity-round-2.md"]
        res = td.check_required_artifacts(_roles_transcript(self.THREE_ROUNDS, artifacts))
        self.assertFalse(res["passed"])
        self.assertIn("round(s) [2]", res["message"])

    def test_pre_witness_expected_path_is_unaffected(self) -> None:
        legacy = ["orchestrator", "planner", "tester", "implementer", "tester", "reviewer"]
        roles = ["orchestrator", "planner", "backend-tester", "endpoint-builder", "backend-tester", "reviewer"]
        self.assertTrue(td.check_role_order(_roles_transcript(roles), legacy)["passed"])


if __name__ == "__main__":
    unittest.main()
