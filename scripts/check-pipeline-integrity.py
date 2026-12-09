#!/usr/bin/env python3
"""Confirm .github/workflows/ci.yml has not been quietly weakened.

Checks:
  - the gating jobs (policy-gate, eval-gate, pipeline-integrity) exist and
    neither the job nor any of its steps sets continue-on-error: true
  - audit-trail exists and keeps `if: always()`
  - audit-trail needs every gating job, so their results reach the record
  - the change-type-check classifier exists

With --report PATH, also writes a JSON report in the same shape as the
pytest --json-report files the other jobs produce (exitcode, summary, tests).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

GATING_JOBS = ("policy-gate", "eval-gate", "pipeline-integrity")
WORKFLOW = Path(".github/workflows/ci.yml")


def run_checks(jobs: dict) -> list[tuple[str, str | None]]:
    """Return (check name, failure message or None) for every check."""
    results: list[tuple[str, str | None]] = []

    for name in GATING_JOBS:
        job = jobs.get(name)
        problem = None
        if job is None:
            problem = f"required gating job '{name}' is missing"
        elif job.get("continue-on-error") is True:
            problem = f"gating job '{name}' has continue-on-error: true, which disables the gate"
        else:
            for step in job.get("steps", []):
                if step.get("continue-on-error") is True:
                    label = step.get("name") or step.get("uses") or "unnamed step"
                    problem = f"gating job '{name}' step '{label}' has continue-on-error: true"
                    break
        results.append((f"{name}_is_not_continue_on_error", problem))

    audit = jobs.get("audit-trail")
    if audit is None:
        results.append(("audit_trail_runs_always", "audit-trail job is missing"))
        results.append(("audit_trail_needs_gates", "audit-trail job is missing"))
    else:
        always = "always()" in str(audit.get("if", ""))
        results.append(("audit_trail_runs_always",
                        None if always else "audit-trail job must keep 'if: always()'"))
        needs = audit.get("needs", [])
        needs = [needs] if isinstance(needs, str) else needs
        missing = [g for g in GATING_JOBS if g not in needs]
        results.append(("audit_trail_needs_gates",
                        None if not missing else f"audit-trail needs is missing {missing}"))

    results.append(("classifier_exists",
                    None if "change-type-check" in jobs else "change-type-check classifier is missing"))
    return results


def write_report(path: Path, results, started: float, exitcode: int) -> None:
    failed = sum(1 for _, problem in results if problem)
    tests = []
    for name, problem in results:
        test = {"nodeid": f"{WORKFLOW.as_posix()}::{name}", "outcome": "failed" if problem else "passed"}
        if problem:
            test["call"] = {"outcome": "failed", "longrepr": problem}
        tests.append(test)
    report = {
        "created": time.time(),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "duration": round(time.time() - started, 4),
        "exitcode": exitcode,
        "root": str(Path.cwd()),
        "summary": {"passed": len(results) - failed, "failed": failed,
                    "total": len(results), "collected": len(results)},
        "tests": tests,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, help="write a JSON report here")
    args = parser.parse_args()
    started = time.time()

    try:
        with open(WORKFLOW, encoding="utf-8") as f:
            jobs = (yaml.safe_load(f) or {}).get("jobs") or {}
        results = run_checks(jobs)
    except (OSError, yaml.YAMLError) as exc:
        results = [("workflow_parses", f"cannot read {WORKFLOW}: {exc}")]

    errors = [problem for _, problem in results if problem]
    exitcode = 1 if errors else 0
    if args.report:
        write_report(args.report, results, started, exitcode)

    if errors:
        print("Pipeline integrity check FAILED:")
        for problem in errors:
            print(f"  - {problem}")
    else:
        print(f"Pipeline integrity check passed ({len(results)} checks)")
    return exitcode


if __name__ == "__main__":
    raise SystemExit(main())
