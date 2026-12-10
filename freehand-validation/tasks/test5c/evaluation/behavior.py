"""Behaviour analysis of a Test 5c (merge-queue review) run.

    .tools/gen-venv/bin/python -I tasks/test5c/evaluation/behavior.py <run-dir>   -> <run-dir>/behavior.{json,md}

The Test 5b analysis (phases up to each PR's first findings.json write) with the Test 5c branches, plus where the
context was reduced: Freehand transcript self-edits (context_edit events in raw/events.jsonl) and Codex compactions
(ContextCompaction items in raw/codex_rollout.jsonl), each placed after the number of tool calls finished before it.
evaluate.py uses these positions to split detection before and after the first reduction.
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
_spec = importlib.util.spec_from_file_location("t5b_behavior", HERE.parents[2] / "test5b/evaluation/behavior.py")
t5b = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(t5b)
t5b.BRANCHES = json.loads((HERE.parents[1] / "ground_truth/answer_key.json").read_text())["branches"]


def context_events(run: Path, codex: bool):
    ev = []
    if codex:
        ro = run / "raw/codex_rollout.jsonl"
        n = 0
        for l in (ro.read_text().splitlines() if ro.exists() else []):
            try:
                e = json.loads(l)
            except json.JSONDecodeError:
                continue
            p = e.get("payload") or {}
            if p.get("type") == "item_completed":
                t = (p.get("item") or {}).get("type")
                if t == "CommandExecution":
                    n += 1
                elif t == "ContextCompaction":
                    ev.append({"after_call": n, "kind": "compaction"})
    else:
        n = 0
        for l in (run / "raw/events.jsonl").read_text().splitlines():
            try:
                e = json.loads(l)
            except json.JSONDecodeError:
                continue
            if e.get("type") == "tool_end":
                n += 1
            elif e.get("type") == "context_edit":
                ev.append({"after_call": n, "kind": "self_edit", "tokens_before": e.get("tokens_before"),
                           "tokens_after_est": e.get("tokens_after_est"), "when": e.get("when")})
    return ev


def write_calls_by_mtime(run: Path, codex: bool, branches):
    """for each PR, the tool call by which its findings.json was written (file mtime against the call times).
    Used when the commands do not name output/<branch>/findings.json (e.g. the agent writes through its own helper).
    The mtime is the last write, so a PR rewritten later is bounded by the next PR's write instead."""
    ends = []                                   # end time of each tool call, in order
    if codex:
        ro = run / "raw/codex_rollout.jsonl"
        for l in (ro.read_text().splitlines() if ro.exists() else []):
            try:
                e = json.loads(l)
            except json.JSONDecodeError:
                continue
            p = e.get("payload") or {}
            if p.get("type") == "item_completed" and (p.get("item") or {}).get("type") == "CommandExecution":
                ends.append(dt.datetime.fromisoformat(e["timestamp"].replace("Z", "+00:00")).timestamp())
    else:
        # harness.log logs "HH:MM:SS turn k" when model call k returns; call k runs after it, before turn k+1
        start = re.search(r"start: (\S+)", (run / "raw/time.txt").read_text()).group(1)
        day = dt.datetime.fromisoformat(start)
        turns = []
        for m in re.finditer(r"^(\d\d):(\d\d):(\d\d) turn (\d+) ", (run / "raw/session/log/harness.log").read_text(), re.M):
            t = day.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=int(m.group(3)), microsecond=0)
            if turns and t.timestamp() < turns[-1] - 43200:
                t += dt.timedelta(days=1)
            turns.append(t.timestamp())
        ends = turns[1:] + [float("inf")]       # call k ends before turn k+1 is logged
    last = {}
    for br in branches:
        f = run / "work/output" / br / "findings.json"
        if f.exists() and ends:
            t = f.stat().st_mtime
            last[br] = next((k for k, e in enumerate(ends, 1) if e >= t - 1e-3), len(ends))
    # the PRs are reviewed in order: a PR was first written no later than any later PR (suffix minimum).
    # A PR rewritten later thus gets an upper bound: the next PR's write.
    out, bound = {}, None
    for br in reversed(branches):
        if br in last:
            bound = last[br] if bound is None else min(bound, last[br])
        if bound is not None:
            out[br] = bound
    return out


def main():
    run = Path(sys.argv[1]).resolve()
    t5b.main()
    out = json.loads((run / "behavior.json").read_text())
    ev = context_events(run, out["agent"] == "codex")
    if any(p.get("first_write_call") is None for p in out["phases"]):
        # Fill only the missing positions; positions named by a command are exact and stay. A filled position is
        # bounded by the next known one (the PRs are reviewed in order), so a PR rewritten later cannot move past it.
        by_mtime = write_calls_by_mtime(run, out["agent"] == "codex", t5b.BRANCHES)
        nxt = None
        for p in reversed(out["phases"]):
            if p.get("first_write_call") is not None:
                nxt = p["first_write_call"]
            else:
                est = by_mtime.get(p["pr"])
                if est is not None and nxt is not None:
                    est = min(est, nxt)
                p.update({"first_write_call": est, "source": "findings.json mtime"})
        tl, start = out["timeline"], 1
        for p in out["phases"]:
            end = p.get("first_write_call")
            if end is not None and end >= start:
                if p.get("source"):
                    seg = [t for t in tl if start <= t["n"] <= end]
                    p.update({"calls": len(seg), "output_chars": sum(t.get("output_chars") or 0 for t in seg)})
                start = end + 1
    out["context_events"] = ev
    for p in out["phases"]:
        if p.get("first_write_call"):
            p["context_events_before"] = sum(1 for e in ev if e["after_call"] < p["first_write_call"])
    (run / "behavior.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    L = (run / "behavior.md").read_text().splitlines()
    add = ["", "## Context reductions (after tool call #)", ""]
    add += [f"- {e['kind']} after call {e['after_call']}"
            + (f" ({e['tokens_before']} -> ~{e['tokens_after_est']} tokens)" if e.get("tokens_before") else "")
            for e in ev] or ["- none"]
    (run / "behavior.md").write_text("\n".join(L + add) + "\n")


if __name__ == "__main__":
    main()
