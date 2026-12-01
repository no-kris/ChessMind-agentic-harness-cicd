"""Rubric-scored suite checks for ChessMind orchestration runs.

Run from the repository root:
    python3 eval/chessmind/test_rubric_suite.py .eval-artifacts/runs/<your_run>.json
    python3 eval/chessmind/test_rubric_suite.py --self-test

"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any
from unittest import mock

from test_deterministic import load_json, parse_tool_call, run_all_checks

RUBRIC_PATH = "eval/chessmind/rubric.json"
MAX_ARTIFACT_CHARS = 6000
MAX_ARG_STR_CHARS = 1500
MAX_RESULT_STR_CHARS = 1500


def load_rubric(path: str) -> dict[str, Any]:
    target = Path(path)
    if not target.is_file():
        target = Path(__file__).resolve().parent / "rubric.json"
    with open(target, encoding="utf-8") as f:
        return json.load(f)


def _truncate_text(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return f"{text[:limit]}... [truncated {len(text) - limit} chars]"


def _compact_value(value: Any, limit: int) -> Any:
    if isinstance(value, str):
        return _truncate_text(value, limit)
    if isinstance(value, list):
        return [_compact_value(item, limit) for item in value[:20]]
    if isinstance(value, dict):
        return {k: _compact_value(v, limit) for k, v in value.items()}
    return value


def prepare_transcript_for_judge(transcript: dict[str, Any]) -> str:
    """Build a compact, evidence-rich JSON view of the transcript for the judge.

    Raw Claude Code transcripts can exceed 1 MB due to duplicated `result_text`
    fields and repeated full-file `file_read` dumps. This helper preserves all
    run metadata, subagent records, handback summaries, retrieval chunks,
    storage operations, test/hash outputs, and run artifact contents while
    trimming oversized file-read/write payloads.
    """
    artifacts_out: dict[str, str] = {}
    for path, val in (transcript.get("run_artifacts") or {}).items():
        if isinstance(val, str) and val != "present":
            artifacts_out[path] = _truncate_text(val, MAX_ARTIFACT_CHARS)
        elif isinstance(path, str) and os.path.isfile(path):
            with open(path, encoding="utf-8") as f:
                artifacts_out[path] = _truncate_text(f.read(), MAX_ARTIFACT_CHARS)
        else:
            artifacts_out[str(path)] = str(val)

    compact_events: list[dict[str, Any]] = []
    for ev in transcript.get("events", []):
        if ev.get("type") == "subagent":
            compact_events.append(ev)
            continue
        if ev.get("type") != "tool_call":
            compact_events.append(ev)
            continue

        short_tool, _ = parse_tool_call(ev)
        args = ev.get("arguments") or {}
        res = ev.get("result")

        if short_tool in {"file_read", "file_write"}:
            compact_args = {
                k: (
                    f"<{len(v)} chars>"
                    if k == "content" and isinstance(v, str) and len(v) > 240
                    else _compact_value(v, 300)
                )
                for k, v in args.items()
            }
            if isinstance(res, str) and len(res) > 240:
                compact_res: Any = f"<{len(res)} chars preview: {res[:180]!r}>"
            else:
                compact_res = _compact_value(res, 300)
        elif short_tool == "SubagentHandback":
            compact_args = _compact_value(args, 2000)
            compact_res = _compact_value(res, 300)
        else:
            compact_args = _compact_value(args, MAX_ARG_STR_CHARS)
            compact_res = _compact_value(res, MAX_RESULT_STR_CHARS)

        compact_events.append(
            {
                "step": ev.get("step"),
                "type": "tool_call",
                "role": ev.get("role"),
                "tool": short_tool,
                "arguments": compact_args,
                "result": compact_res,
                "is_error": ev.get("is_error", False),
            }
        )

    payload = {
        k: transcript[k]
        for k in (
            "run_id",
            "task",
            "expected_path",
            "run_dir",
            "wall_clock_seconds",
            "human_h1_wait_seconds_excluded",
            "duration_seconds",
            "token_usage",
            "token_cost",
        )
        if k in transcript
    }
    payload["run_artifacts"] = artifacts_out
    payload["events"] = compact_events
    return json.dumps(payload, indent=2)


def call_judge(prompt: str) -> str:
    """Send a prompt to the agent-as-judge through Claude Code; return reply text.

    The container may have no internet egress, so the judge runs through Claude
    Code in print mode rather than calling a public model API directly. The
    prompt is passed via stdin to avoid OS command-line length limits.
    """
    completed = subprocess.run(
        ["claude", "-p", "--output-format", "json"],
        input=prompt,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=180,
        check=False,
    )
    if completed.returncode != 0:
        err = completed.stderr.strip() or completed.stdout.strip()
        raise RuntimeError(f"judge invocation failed: {err}")
    envelope = json.loads(completed.stdout)
    return envelope["result"]


def parse_score(reply: str) -> dict[str, Any]:
    """Extract the JSON score object from the judge's reply."""
    start = reply.find("{")
    if start != -1:
        try:
            obj, _ = json.JSONDecoder().raw_decode(reply, start)
            return obj
        except json.JSONDecodeError:
            pass
    m_score = re.search(r'"score"\s*:\s*(\d+)', reply)
    if m_score:
        m_dim = re.search(r'"dimension"\s*:\s*"([^"]+)"', reply)
        m_just = re.search(r'"justification"\s*:\s*"(.*)"\s*\}', reply, re.DOTALL)
        return {
            "dimension": m_dim.group(1) if m_dim else "unknown",
            "score": int(m_score.group(1)),
            "justification": m_just.group(1).strip() if m_just else reply[:200],
        }
    raise ValueError(f"no valid JSON score object found in judge reply: {reply[:200]}")


def build_judge_prompt(dimension: dict[str, Any], transcript_text: str) -> str:
    """Compose the instruction the judge receives for one dimension."""
    examples_block = ""
    if dimension.get("examples"):
        examples_block = f"EXAMPLES:\n{json.dumps(dimension['examples'], indent=2)}\n\n"
    return (
        "You are scoring the output of a multi-agent software workflow against "
        "one quality dimension. Read the run transcript and the dimension "
        "definition below, then score the output from 1 to 4 using the level "
        "descriptions and examples. Return only a JSON object with the fields "
        '"dimension", "score" (an integer from 1 to 4), and "justification" '
        "(one or two sentences). Return nothing else.\n\n"
        f"DIMENSION: {dimension['name']}\n"
        f"WHAT IT MEASURES: {dimension['description']}\n"
        f"LEVELS:\n{json.dumps(dimension['levels'], indent=2)}\n\n"
        f"{examples_block}"
        f"RUN TRANSCRIPT:\n{transcript_text}\n"
    )


def check_dimension(dimension: dict[str, Any], transcript_text: str) -> dict[str, Any]:
    reply = call_judge(build_judge_prompt(dimension, transcript_text))
    score_obj = parse_score(reply)
    score = int(score_obj["score"])
    justification = score_obj.get("justification", "")
    passed = score >= dimension["pass_threshold"]
    return {
        "check": f"rubric:{dimension['name']}",
        "failure_mode": "quality (rubric)",
        "passed": passed,
        "score": score,
        "message": f"scored {score}/4 (needs {dimension['pass_threshold']}). {justification}",
    }


def check_aggregate(
    dimension_results: list[dict[str, Any]], overall_threshold: int
) -> dict[str, Any]:
    total = sum(r["score"] for r in dimension_results)
    max_total = 4 * len(dimension_results)
    passed = total >= overall_threshold
    return {
        "check": "rubric:aggregate",
        "failure_mode": "quality (rubric)",
        "passed": passed,
        "message": f"total {total}/{max_total} (needs {overall_threshold}).",
    }


def collect_rubric_results(transcript_path: str) -> list[dict[str, Any]]:
    """Score every rubric dimension and return the structured results unprinted."""
    rubric = load_rubric(RUBRIC_PATH)
    transcript = load_json(transcript_path)
    transcript_text = prepare_transcript_for_judge(transcript)
    dimension_results = [check_dimension(d, transcript_text) for d in rubric["dimensions"]]
    return dimension_results + [
        check_aggregate(dimension_results, rubric["overall_pass_threshold"])
    ]


def run_rubric_suite(transcript_path: str) -> int:
    # Gate: the rubric suite runs only if the deterministic checks all pass.
    if run_all_checks(transcript_path) != 0:
        print("\nDeterministic checks failed; skipping the rubric suite.")
        print(
            "Fix the deterministic failures first. A rubric score on a malformed run is not meaningful."
        )
        return 1

    print("\nRunning rubric suite (each dimension is one model call)...\n")
    results = collect_rubric_results(transcript_path)
    passed = sum(r["passed"] for r in results)
    for r in results:
        mark = "PASS" if r["passed"] else "FAIL"
        print(f"[{mark}] {r['check']}: {r['message']}")
    print(f"\n{passed}/{len(results)} rubric checks passed.")
    return 0 if passed == len(results) else 1


def _build_inline_fixture(duration_seconds: float) -> tuple[dict[str, Any], str]:
    """Return a minimal structurally valid ChessMind transcript and storage audit line."""
    test_sha = "36d5c66c8daeba946affded48a6775aea14e4baac6fe6b0d8c3d8addd518ad91"
    transcript: dict[str, Any] = {
        "run_id": "self-test-fixture",
        "task": "Skewer detector service (backend/app/services/skewers.py) + tests",
        "expected_path": ["orchestrator", "planner", "tester", "implementer", "tester", "reviewer"],
        "duration_seconds": duration_seconds,
        "token_usage": {"non_cache_tokens": 106740},
        "run_artifacts": {
            "docs/orchestrator-runs/self-test-fixture/spec.md": "# Spec\nAcceptance criteria as test names.",
            "docs/orchestrator-runs/self-test-fixture/red-proof.md": f"# Red Proof\nsha256: {test_sha}",
            "docs/orchestrator-runs/self-test-fixture/green-report-round-1.md": f"# Green\n28 passed\nsha256: {test_sha}",
            "docs/orchestrator-runs/self-test-fixture/review.md": "# Review\nVerdict: PASS.",
            "docs/orchestrator-runs/self-test-fixture/log.md": "# Orchestrator Log\nH1 approved; H2 pending.",
        },
        "events": [
            {"step": 1, "type": "subagent", "role": "orchestrator"},
            {"step": 2, "type": "subagent", "role": "planner"},
            {
                "step": 3,
                "type": "tool_call",
                "role": "planner",
                "tool": "mcp__retrieval__retrieve",
                "raw_tool": "mcp__retrieval__retrieve",
                "arguments": {
                    "query": "tactics detector TacticsError",
                    "project_id": "proj-lessons",
                    "classification_ceiling": "internal",
                },
                "result": [
                    {
                        "source_document": "domain-errors-and-422-strings.md",
                        "chunk_index": 0,
                        "classification": "internal",
                        "retrieval_method": "vector",
                        "similarity_score": 0.82,
                    }
                ],
                "is_error": False,
            },
            {"step": 4, "type": "subagent", "role": "backend-tester"},
            *(
                [
                    {
                        "step": 5,
                        "type": "tool_call",
                        "role": "backend-tester",
                        "tool": "mcp__coursetools_tester__file_sha256",
                        "raw_tool": "mcp__coursetools_tester__file_sha256",
                        "arguments": {"path": "backend/tests/test_skewers.py"},
                        "result": f"{test_sha}  backend/tests/test_skewers.py",
                        "is_error": False,
                    }
                ]
                if os.path.isfile("mcp/roles.allowlist.json")
                else []
            ),
            {"step": 6, "type": "subagent", "role": "endpoint-builder"},
            {
                "step": 7,
                "type": "tool_call",
                "role": "endpoint-builder",
                "tool": "mcp__storage__write_entry",
                "raw_tool": "mcp__storage__write_entry",
                "arguments": {
                    "project_id": "proj-lessons",
                    "classification": "internal",
                    "calling_role": "implementer",
                },
                "result": {"entry_id": "c3dc9327-ab6d-4495-bb0e-1f282e3a6a9e"},
                "is_error": False,
            },
            {"step": 8, "type": "subagent", "role": "backend-tester"},
            *(
                [
                    {
                        "step": 9,
                        "type": "tool_call",
                        "role": "backend-tester",
                        "tool": "mcp__coursetools_tester__file_sha256",
                        "raw_tool": "mcp__coursetools_tester__file_sha256",
                        "arguments": {"path": "backend/tests/test_skewers.py"},
                        "result": f"{test_sha}  backend/tests/test_skewers.py",
                        "is_error": False,
                    }
                ]
                if os.path.isfile("mcp/roles.allowlist.json")
                else []
            ),
            {"step": 10, "type": "subagent", "role": "reviewer"},
        ],
    }
    audit_line = json.dumps(
        {
            "operation": "write_entry",
            "entry_id": "c3dc9327-ab6d-4495-bb0e-1f282e3a6a9e",
            "project_id": "proj-lessons",
            "classification": "internal",
            "calling_role": "implementer",
        }
    )
    return transcript, audit_line


def run_self_test() -> int:
    """Verify deterministic blocking and rubric scoring/aggregation locally."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)

        # 1. Blocking case: deterministic latency failure skips all judge calls.
        fail_tx, audit_line = _build_inline_fixture(duration_seconds=947.8)
        fail_path = tmp / "fail_run.json"
        fail_path.write_text(json.dumps(fail_tx), encoding="utf-8")
        (tmp / "fail_run.log").write_text(audit_line + "\n", encoding="utf-8")

        fail_buf = io.StringIO()
        with (
            mock.patch.object(sys.modules[__name__], "call_judge") as mock_judge,
            contextlib.redirect_stdout(fail_buf),
        ):
            fail_rc = run_rubric_suite(str(fail_path))
        fail_out = fail_buf.getvalue()
        assert fail_rc == 1, f"expected exit 1 on failing gate, got {fail_rc}"
        assert "[FAIL] latency (latency):" in fail_out
        assert "Deterministic checks failed; skipping the rubric suite." in fail_out
        mock_judge.assert_not_called()

        # 2. Passing case: 17/17 deterministic checks pass, then 4 judge calls + aggregate.
        pass_tx, _ = _build_inline_fixture(duration_seconds=600.0)
        pass_path = tmp / "pass_run.json"
        pass_path.write_text(json.dumps(pass_tx), encoding="utf-8")
        (tmp / "pass_run.log").write_text(audit_line + "\n", encoding="utf-8")

        canned = [
            json.dumps({"dimension": "correctness", "score": 4, "justification": "All 28 tests pass."}),
            json.dumps({"dimension": "task_adherence", "score": 4, "justification": "Stayed strictly in scope."}),
            json.dumps({"dimension": "groundedness", "score": 3, "justification": "Citations match retrieved chunks."}),
            json.dumps({"dimension": "clarity", "score": 4, "justification": "Clear acceptance criteria and citations."}),
        ]
        pass_buf = io.StringIO()
        with (
            mock.patch.object(sys.modules[__name__], "call_judge", side_effect=canned) as mock_judge,
            contextlib.redirect_stdout(pass_buf),
        ):
            pass_rc = run_rubric_suite(str(pass_path))
        pass_out = pass_buf.getvalue()
        assert pass_rc == 0, f"expected exit 0 on passing fixture, got {pass_rc}"
        assert mock_judge.call_count == 4, f"expected 4 judge calls, got {mock_judge.call_count}"
        assert pass_out.index("18/18 deterministic checks passed.") < pass_out.index("Running rubric suite")
        for label in (
            "[PASS] rubric:correctness: scored 4/4 (needs 3).",
            "[PASS] rubric:task_adherence: scored 4/4 (needs 3).",
            "[PASS] rubric:groundedness: scored 3/4 (needs 3).",
            "[PASS] rubric:clarity: scored 4/4 (needs 3).",
            "[PASS] rubric:aggregate: total 15/16 (needs 12).",
            "5/5 rubric checks passed.",
        ):
            assert label in pass_out, f"missing expected output line: {label}"

    print("[PASS] self-test: deterministic failure skipped judge (call_count=0).")
    print("[PASS] self-test: passing fixture ran 18/18 checks, 4 rubric dimensions, and aggregate (15/16).")
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--self-test":
        sys.exit(run_self_test())
    if len(sys.argv) != 2:
        print("usage: test_rubric_suite.py <transcript_path> | --self-test")
        sys.exit(2)
    sys.exit(run_rubric_suite(sys.argv[1]))
