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
        {"pattern": "docs/iteration-log-test-author.md", "mode": "write"},
    ],
    "implementer": [
        {"pattern": "backend/app/api/**", "mode": "untracked"},
        {"pattern": "backend/app/services/**", "mode": "untracked"},
        {"pattern": "docs/orchestrator-runs/*/implementer-log.md", "mode": "write"},
    ],
    "reviewer": [{"pattern": "docs/orchestrator-runs/*/review.md", "mode": "write"}],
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


if __name__ == "__main__":
    unittest.main()
