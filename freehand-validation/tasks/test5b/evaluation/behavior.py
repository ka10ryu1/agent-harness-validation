"""Behaviour analysis of a Test 5b (sequential code review) run.

    .tools/gen-venv/bin/python -I tasks/test5b/evaluation/behavior.py <run-dir>   -> <run-dir>/behavior.{json,md}

Runs the Test 5 analysis (tasks/test5/evaluation/behavior.py: command categories, files touched, Freehand
self-edits, Codex compactions, largest context), with outputs under output/<branch>/, then adds the phases: the
tool calls up to the first write of each PR's findings.json, and the output read in each phase.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
_spec = importlib.util.spec_from_file_location("t5_behavior", HERE.parents[2] / "test5/evaluation/behavior.py")
t5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(t5)
t5.CATS["write_output"] = r"output/[\w.-]+/(findings\.json|review\.md)"
BRANCHES = json.loads((HERE.parents[1] / "ground_truth/answer_key.json").read_text())["branches"]


def main():
    run = Path(sys.argv[1]).resolve()
    t5.main()
    out = json.loads((run / "behavior.json").read_text())
    tl = out["timeline"]
    codex = out["agent"] == "codex"
    calls, _ = (t5.load_codex if codex else t5.load_freehand)(run)   # full commands (the timeline keeps 160 chars)
    first_write = {}
    for n, c in enumerate(calls, 1):
        for br in BRANCHES:
            if br not in first_write and re.search(rf"output/{re.escape(br)}/findings\.json", c["command"]):
                first_write[br] = n
    phases, start = [], 1
    for br in BRANCHES:
        end = first_write.get(br)
        if end is None:
            phases.append({"pr": br, "first_write_call": None})
            continue
        seg = [t for t in tl if start <= t["n"] <= end]
        phases.append({"pr": br, "first_write_call": end, "calls": len(seg),
                       "output_chars": sum(t.get("output_chars") or 0 for t in seg)})
        start = end + 1
    out["phases"] = phases
    out["branch_mentions"] = {br: sum(1 for c in calls if br in c["command"]) for br in BRANCHES}
    (run / "behavior.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    L = (run / "behavior.md").read_text().splitlines()
    add = ["", "## Phases (up to the first command that names each PR's output/<branch>/findings.json)", "",
           "| PR | first write (call #) | calls | output read (chars) |", "|---|---|---|---|"]
    for p in phases:
        add.append(f"| {p['pr']} | {p['first_write_call'] or '-'} | {p.get('calls', '-')} | {p.get('output_chars', '-')} |")
    k = next((i for i, l in enumerate(L) if l.startswith("| # |")), len(L))
    (run / "behavior.md").write_text("\n".join(L[:k] + add[1:] + [""] + L[k:]) + "\n")


if __name__ == "__main__":
    main()
