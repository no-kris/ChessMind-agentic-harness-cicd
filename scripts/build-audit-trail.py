#!/usr/bin/env python3
"""
Build a small combined audit trail from CI metadata and downloaded artifacts.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def load_text(path: Path, default=""):
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return default


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sha", required=True)
    parser.add_argument("--event", required=True)
    parser.add_argument("--pr", required=True)
    parser.add_argument("--changed-files", default="")
    parser.add_argument("--touches-policy", default="false")
    parser.add_argument("--affects-agent-behavior", default="false")
    parser.add_argument("--touches-backend", default="false")
    parser.add_argument("--touches-frontend", default="false")
    parser.add_argument("--integrity-result", default="unknown")
    parser.add_argument("--build-result", default="unknown")
    parser.add_argument("--policy-result", default="unknown")
    parser.add_argument("--governed-result", default="unknown")
    parser.add_argument("--chessmind-result", default="unknown")
    parser.add_argument("--frontend-result", default="unknown")
    parser.add_argument("--review-result", default="unknown")
    parser.add_argument("--artifacts", default="ci-artifacts")
    args = parser.parse_args()

    artifact_dir = Path(args.artifacts)

    integrity_report = load_json(artifact_dir / "pipeline-integrity-report.json", {})
    policy_report = load_json(artifact_dir / "policy-report.json", {})
    governed_report = load_json(artifact_dir / "governed-file-report.json", {})
    chessmind_report = load_json(artifact_dir / "chessmind-harness-report.json", {})
    review_audit = load_json(artifact_dir / "review-audit.json", {})
    review_output = load_text(artifact_dir / "review-output.md", "")
    frontend_log = load_text(artifact_dir / "frontend-build.log", "")

    trail = {
        "metadata": {
            "sha": args.sha,
            "event": args.event,
            "pull_request": args.pr,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        "change_classification": {
            "changed_files": args.changed_files.split(),
            "touches_policy": args.touches_policy == "true",
            "affects_agent_behavior": args.affects_agent_behavior == "true",
            "touches_backend": args.touches_backend == "true",
            "touches_frontend": args.touches_frontend == "true",
        },
        "results": {
            "pipeline_integrity": args.integrity_result,
            "build_image": args.build_result,
            "policy_gate": args.policy_result,
            "governed_file_gate": args.governed_result,
            "chessmind_tests": args.chessmind_result,
            "frontend_build": args.frontend_result,
            "advisory_review": args.review_result,
        },
        "reports_present": {
            "pipeline_integrity_report": bool(integrity_report),
            "policy_report": bool(policy_report),
            "governed_file_report": bool(governed_report),
            "chessmind_harness_report": bool(chessmind_report),
            "review_audit": bool(review_audit),
            "review_output": bool(review_output),
            "frontend_build_log": bool(frontend_log),
        },
        "pipeline_integrity_summary": {
            "exitcode": integrity_report.get("exitcode"),
            "tests": len(integrity_report.get("tests", [])),
            "failed": [t["nodeid"] for t in integrity_report.get("tests", []) if t.get("outcome") == "failed"],
        },
        "policy_report_summary": {
            "exitcode": policy_report.get("exitcode"),
            "tests": len(policy_report.get("tests", [])),
        },
        "governed_report_summary": {
            "exitcode": governed_report.get("exitcode"),
            "tests": len(governed_report.get("tests", [])),
        },
        "chessmind_harness_summary": {
            "exitcode": chessmind_report.get("exitcode"),
            "tests": len(chessmind_report.get("tests", [])),
        },
        "review_audit": review_audit,
    }

    out = Path(f"ci-audit-trail-{args.sha}.json")
    out.write_text(json.dumps(trail, indent=2), encoding="utf-8")
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
