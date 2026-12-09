"""Behaviour analysis of a Test 5c (merge-queue review) run.

    .tools/gen-venv/bin/python -I tasks/test5c/evaluation/behavior.py <run-dir>   -> <run-dir>/behavior.{json,md}

The Test 5b analysis (phases up to each PR's first findings.json write) with the Test 5c branches, plus where the
context was reduced: Freehand transcript self-edits (context_edit events in raw/events.jsonl) and Codex compactions
(ContextCompaction items in raw/codex_rollout.jsonl), each placed after the number of tool calls finished before it.
evaluate.py uses these positions to split detection before and after the first reduction.
"""
from __future__ import annotations

import importlib.util
import json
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


def main():
    run = Path(sys.argv[1]).resolve()
    t5b.main()
    out = json.loads((run / "behavior.json").read_text())
    ev = context_events(run, out["agent"] == "codex")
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
