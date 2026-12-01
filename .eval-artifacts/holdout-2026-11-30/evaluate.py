"""Evaluate one holdout task run for the 2026-11-30 holdout measurement.

Run inside the chessmind container from /workspace, after the task's session ends:
    python .eval-artifacts/holdout-2026-11-30/evaluate.py <HO-ID> <root_agent_id>

<root_agent_id> is the orchestrator agent id (HO-01..HO-04, HO-06) or the standalone
backend-tester agent id (HO-05). The same script, harness and settings are used for
every task. It does not change prompts, routing, scopes, tools, rubric or tests.

Steps:
  1. Locate the agent's Claude Code session and build the transcript with
     .eval-artifacts/build_transcript.py into <task dir>/eval/.
  2. Set transcript metadata from docs/holdout-task-set.md: the task text and the
     expected role path (the builder hard-codes the full TDD path and a stale label).
  3. Run eval/chessmind/test_deterministic.py and eval/chessmind/test_rubric_suite.py (the rubric suite
     runs the judge only when the deterministic gate passes). Save both outputs.
  4. Move the run's outputs out of the working tree into <task dir>/outputs/, and save
     then revert edits to tracked files, so the next task starts from the same tree.
"""

from __future__ import annotations

import glob
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

MEASUREMENT_DIR = Path(".eval-artifacts/holdout-2026-11-30")
SESSIONS_ROOT = Path("/root/.claude/projects/-workspace")
HOLDOUT_DOC = Path("docs/holdout-task-set.md")

EXPECTED_PATHS = {
    "HO-01": ["orchestrator", "planner"],
    "HO-02": ["orchestrator", "planner", "tester", "implementer", "tester", "reviewer"],
    "HO-03": ["orchestrator", "planner", "tester", "implementer", "tester", "reviewer"],
    "HO-04": ["orchestrator", "planner", "tester", "implementer", "tester", "reviewer"],
    "HO-05": ["tester"],
    "HO-06": ["orchestrator", "planner"],
}


def run_id_for(ho: str) -> str:
    return f"holdout-{ho.lower()}-2026-11-30"


def task_text(ho: str) -> str:
    doc = HOLDOUT_DOC.read_text(encoding="utf-8")
    section = doc.split(f"## {ho}", 1)[1].split("\n## ", 1)[0]
    match = re.search(r'\*\*Task description:\*\* "(.+?)"\n', section, re.S)
    return match.group(1) if match else ho


def sh(cmd: list[str], out: Path | None = None) -> int:
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    text = proc.stdout + proc.stderr
    if out:
        out.write_text(text, encoding="utf-8")
    print(text.rstrip())
    return proc.returncode


def main() -> int:
    ho, agent_id = sys.argv[1], sys.argv[2]
    if ho not in EXPECTED_PATHS:
        sys.exit(f"unknown holdout id {ho}")
    run_id = run_id_for(ho)
    task_dir = MEASUREMENT_DIR / ho
    eval_dir = task_dir / "eval"
    eval_dir.mkdir(parents=True, exist_ok=True)

    metas = glob.glob(str(SESSIONS_ROOT / "*" / "subagents" / f"agent-{agent_id}.meta.json"))
    if len(metas) != 1:
        sys.exit(f"expected one session for agent {agent_id}, found {metas}")
    subagents_dir = Path(metas[0]).parent
    session_id = subagents_dir.parent.name
    baseline = Path(f".eval-artifacts/runs/{run_id}.baseline.txt")

    # 1. Build the transcript (verbatim raw JSONL copied into eval/<run_id>.raw/).
    sh([sys.executable, ".eval-artifacts/build_transcript.py", str(subagents_dir), agent_id,
        run_id, str(baseline), str(eval_dir)], eval_dir / "build.txt")
    shutil.copy2(SESSIONS_ROOT / f"{session_id}.jsonl", eval_dir / f"session-{session_id}.jsonl")

    # 2. Holdout metadata.
    tpath = eval_dir / f"{run_id}.json"
    transcript = json.loads(tpath.read_text(encoding="utf-8"))
    transcript["task"] = task_text(ho)
    transcript["expected_path"] = EXPECTED_PATHS[ho]
    transcript["holdout_id"] = ho
    transcript["session_id"] = session_id
    tpath.write_text(json.dumps(transcript, indent=2), encoding="utf-8")

    # 3. Deterministic suite, then the gated rubric suite.
    det_rc = sh([sys.executable, "eval/chessmind/test_deterministic.py", str(tpath)],
                eval_dir / f"{run_id}.deterministic.txt")
    rub_rc = sh([sys.executable, "eval/chessmind/test_rubric_suite.py", str(tpath)],
                eval_dir / f"{run_id}.rubric-suite.txt")

    # 4. Move this run's outputs out of the working tree (the measurement dir is
    #    excluded from git status via .git/info/exclude during the pass).
    outputs = task_dir / "outputs"
    autocrlf = subprocess.run(["git", "config", "--get", "core.autocrlf"],
                              capture_output=True, text=True).stdout.strip()
    if autocrlf != "true":
        sys.exit("core.autocrlf is not 'true' in this container: outputs NOT moved "
                 "(git status would include line-ending noise). Set it and rerun step 4.")
    status = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"],
                            capture_output=True, text=True).stdout.splitlines()
    for line in status:
        code, path = line[:2], line[3:].strip('"')
        if path.startswith(str(MEASUREMENT_DIR)):
            continue
        dest = outputs / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        if code == "??":
            shutil.move(path, dest)
        else:
            diff = subprocess.run(["git", "diff", "--", path], capture_output=True, text=True).stdout
            Path(str(dest) + ".diff").write_text(diff, encoding="utf-8")
            shutil.copy2(path, dest)
            subprocess.run(["git", "restore", "--", path], check=True)
    summary = {"holdout_id": ho, "run_id": run_id, "session_id": session_id,
               "root_agent_id": agent_id, "deterministic_exit": det_rc,
               "rubric_suite_exit": rub_rc}
    (task_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\n{ho}: deterministic exit {det_rc}, rubric suite exit {rub_rc}. Saved under {task_dir}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
