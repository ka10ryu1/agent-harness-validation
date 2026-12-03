"""Collect measured metrics for one run directory from Freehand's own logs (journal.jsonl, harness.log, events)."""
import json, re, sys
from pathlib import Path

run = Path(sys.argv[1]); raw = run / "raw"
m = {"run": run.name, "source": "measured from Freehand session logs (journal.jsonl / harness.log / --json events)"}
for line in (raw / "time.txt").read_text().splitlines():
    k, _, v = line.partition(": "); m[k] = v
m["wall_s"] = round(float(m.get("wall_s", 0)), 1)
result = None
tool_ends, tool_errors, ctx_edits = 0, 0, 0
for l in (raw / "events.jsonl").read_text().splitlines():
    try: e = json.loads(l)
    except json.JSONDecodeError: continue
    if e.get("type") == "result": result = e
    elif e.get("type") == "tool_end":
        tool_ends += 1
        r = e.get("result") or ""
        mm = re.search(r"\[exit (-?\d+|timeout)[^\]]*\]\s*$", r)
        if mm and mm.group(1) != "0": tool_errors += 1
    elif e.get("type") == "context_edit": ctx_edits += 1
if result:
    m["status"] = result.get("status"); m["usage"] = result.get("usage")
calls, reasoning = 0, 0
j = raw / "session/log/journal.jsonl"
if j.exists():
    for l in j.read_text().splitlines():
        e = json.loads(l)
        if e.get("kind") == "model_call":
            calls += 1; reasoning += e.get("reasoning_tokens") or 0
m["journal_model_calls"] = calls; m["reasoning_tokens"] = reasoning
ctx = [int(x.replace(",", "")) for x in re.findall(r"context ([\d,]+) /", (raw / "session/log/harness.log").read_text())] \
    if (raw / "session/log/harness.log").exists() else []
m["context_max_tokens"] = max(ctx) if ctx else None
m["context_final_tokens"] = ctx[-1] if ctx else None
m["context_window"] = 272000
m["tool_calls_completed"] = tool_ends; m["tool_calls_nonzero_exit"] = tool_errors
m["context_edit_events"] = ctx_edits
m["human_interventions"] = 0
m["note_cost"] = "usage.cost_usd is Freehand's estimate at API list prices; actual extra payment with ChatGPT Plus sign-in = $0"
print(json.dumps(m, indent=1, ensure_ascii=False))
