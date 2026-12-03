"""Build an eval/chessmind/test_deterministic.py transcript from Claude Code subagent JSONL files.

Usage (repo root):
    python3 .eval-artifacts/build_transcript.py <subagents_dir> <orchestrator_agent_id> \
        <run_id> <baseline_file> <out_dir>

Reads only the raw per-agent JSONL transcripts and .meta.json files written by
Claude Code (not any agent's own summary), and writes:
    <out_dir>/<run_id>.json        transcript (events: subagent + tool_call)
    <out_dir>/<run_id>.log         .memory/storage-audit.log lines added after baseline
    <out_dir>/<run_id>.tools.log   .memory/tools-audit.log lines added after baseline
    <out_dir>/<run_id>.policy.log  .memory/policy-audit.log lines at/after the baseline time
    <out_dir>/<run_id>.raw/        verbatim copies of every agent JSONL + meta.json
"""

from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime
from pathlib import Path


def ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def result_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(c.get("text", "") for c in content if isinstance(c, dict))
    return json.dumps(content)


def parse_result(text: str):
    try:
        val = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return text
    # FastMCP wraps list/scalar returns as {"result": ...}; unwrap for the harness.
    if isinstance(val, dict) and set(val) == {"result"}:
        return val["result"]
    return val


def load_agent(jsonl: Path):
    rows = [json.loads(line) for line in jsonl.open() if line.strip()]
    uses, results, usage_by_msg, seen = [], {}, {}, set()
    last_ts = next((r["timestamp"] for r in rows if r.get("timestamp")), None)
    for row in rows:
        last_ts = row.get("timestamp") or last_ts
        msg = row.get("message") or {}
        content = msg.get("content")
        if row.get("type") == "assistant" and isinstance(msg, dict):
            if msg.get("id") and msg.get("usage"):
                usage_by_msg[msg["id"]] = msg["usage"]
        if not isinstance(content, list):
            continue
        for block in content:
            if block.get("type") == "tool_use":
                # The JSONL repeats an assistant message across rows; keep each tool_use once.
                if block["id"] not in seen:
                    seen.add(block["id"])
                    uses.append((last_ts, block))
            elif block.get("type") == "tool_result":
                results[block["tool_use_id"]] = (last_ts, block)
    stamps = [r["timestamp"] for r in rows if r.get("timestamp")]
    return rows, uses, results, usage_by_msg, min(stamps), max(stamps)


def main() -> None:
    sub_dir, orch_id, run_id, baseline, out_dir = sys.argv[1:6]
    sub_dir, out_dir = Path(sub_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    agents = []
    for meta_path in sorted(sub_dir.glob("agent-*.meta.json")):
        meta = json.loads(meta_path.read_text())
        aid = meta_path.name[len("agent-"):-len(".meta.json")]
        if aid != orch_id and meta.get("parentAgentId") != orch_id:
            continue
        jsonl = sub_dir / f"agent-{aid}.jsonl"
        agents.append((aid, meta, jsonl, *load_agent(jsonl)))

    events, step = [], 0
    usage_total = {"input_tokens": 0, "output_tokens": 0,
                   "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
    raw_events = []
    for aid, meta, jsonl, rows, uses, results, usage, start, end in agents:
        role = meta["agentType"]
        for u in usage.values():
            for k in usage_total:
                usage_total[k] += int(u.get(k) or 0)
        written = sorted({
            b["input"].get("path") for _, b in uses
            if b["name"].endswith("__file_write") and b["input"].get("path")
        })
        raw_events.append((start, 0, {
            "type": "subagent", "role": role, "agent_id": aid,
            "description": meta.get("description"),
            "parent_agent_id": meta.get("parentAgentId"),
            "started_at": start, "ended_at": end,
            "written_files": written,
        }))
        for when, block in uses:
            res_ts, res_block = results.get(block["id"], (None, {}))
            text = result_text(res_block.get("content"))
            raw_events.append((when, 1, {
                "type": "tool_call", "role": role, "agent_id": aid,
                "tool": block["name"], "raw_tool": block["name"],
                "tool_use_id": block["id"], "arguments": block.get("input") or {},
                "result": parse_result(text), "result_text": text,
                "is_error": bool(res_block.get("is_error", False)),
                "timestamp": when, "result_timestamp": res_ts,
            }))

    for _, _, ev in sorted(raw_events, key=lambda e: (ts(e[0]), e[1])):
        step += 1
        ev["step"] = step
        events.append(ev)

    starts = [ts(a[7]) for a in agents]
    ends = [ts(a[8]) for a in agents]
    orch = next(a for a in agents if a[0] == orch_id)
    # Exclude the H1 wait (orchestrator idle between hand-back and resume) from latency.
    orch_rows = [r for r in orch[3] if r.get("timestamp")]
    gaps = sorted(
        (ts(b["timestamp"]) - ts(a["timestamp"])).total_seconds()
        for a, b in zip(orch_rows, orch_rows[1:])
    )
    h1_wait = gaps[-1] if gaps else 0.0
    wall = (max(ends) - min(starts)).total_seconds()

    run_dir = f"docs/orchestrator-runs/{run_id}"
    transcript = {
        "run_id": run_id,
        "task": "Skewer detector service (backend/app/services/skewers.py) + tests",
        # Runs with the gate-witness (decision-013) are checked against the witness path.
        "expected_path": (
            ["orchestrator", "planner", "tester", "witness", "implementer", "tester", "witness", "reviewer"]
            if any(e.get("type") == "subagent" and e.get("role") == "gate-witness" for e in events)
            else ["orchestrator", "planner", "tester", "implementer", "tester", "reviewer"]
        ),
        "run_dir": run_dir,
        "run_artifacts": {str(p): "present" for p in sorted(Path(run_dir).glob("*.md"))},
        "source": "Claude Code subagent JSONL transcripts (verbatim copies in .raw/)",
        "wall_clock_seconds": round(wall, 1),
        "human_h1_wait_seconds_excluded": round(h1_wait, 1),
        "duration_seconds": round(wall - h1_wait, 1),
        "token_usage": {**usage_total,
                        "non_cache_tokens": usage_total["input_tokens"] + usage_total["output_tokens"]},
        "events": events,
    }
    (out_dir / f"{run_id}.json").write_text(json.dumps(transcript, indent=2))

    counts = dict(line.split() for line in Path(baseline).read_text().splitlines()
                  if line.startswith(".memory/"))
    for src, suffix in ((".memory/storage-audit.log", ".log"), (".memory/tools-audit.log", ".tools.log")):
        lines = Path(src).read_text().splitlines(keepends=True)
        (out_dir / f"{run_id}{suffix}").write_text("".join(lines[int(counts[src]):]))

    # The policy hook log was not in the baseline counts; slice it by baseline time instead.
    since = Path(baseline).read_text().splitlines()[0].strip()
    policy = Path(".memory/policy-audit.log")
    if policy.exists():
        kept = [l for l in policy.read_text().splitlines(keepends=True)
                if l.strip() and json.loads(l).get("timestamp", "") >= since]
        (out_dir / f"{run_id}.policy.log").write_text("".join(kept))

    raw = out_dir / f"{run_id}.raw"
    raw.mkdir(exist_ok=True)
    for aid, meta, jsonl, *_ in agents:
        shutil.copy2(jsonl, raw / jsonl.name)
        shutil.copy2(jsonl.with_name(f"agent-{aid}.meta.json"), raw / f"agent-{aid}.meta.json")

    print(f"{len(agents)} agents, {len(events)} events, duration {transcript['duration_seconds']}s "
          f"(wall {wall:.0f}s, H1 wait {h1_wait:.0f}s excluded), "
          f"non-cache tokens {transcript['token_usage']['non_cache_tokens']}")


if __name__ == "__main__":
    main()
