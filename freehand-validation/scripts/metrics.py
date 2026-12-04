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
edits, view_edits, images_viewed, images_removed, failed_calls = 0, 0, 0, 0, 0
j = raw / "session/log/journal.jsonl"
if j.exists():
    for l in j.read_text().splitlines():
        e = json.loads(l)
        if e.get("kind") == "model_call":
            calls += 1; reasoning += e.get("reasoning_tokens") or 0
            failed_calls += e.get("status") not in (None, "completed")
        elif e.get("kind") == "transcript_edit":
            # the model editing its own context. An edit that changes the number of images is an image edit: adding
            # images is how it views them, and it may swap old ones out in the same edit. The journal lists "viewed"
            # only for some edits, so images viewed = max(len(viewed), net images added) is a lower bound.
            ib, ia = int(e.get("images_before") or 0), int(e.get("images_after") or 0)
            if e.get("viewed") or ia != ib:
                view_edits += 1; images_viewed += max(len(e.get("viewed") or []), ia - ib, 0)
                images_removed += max(ib - ia, 0)
            else:
                edits += 1
m["journal_model_calls"] = calls; m["reasoning_tokens"] = reasoning
m["model_calls_not_completed"] = failed_calls
m["context_self_edits"] = edits                 # transcript.json edits that do not change the images
m["image_view_edits"] = view_edits; m["images_viewed"] = images_viewed; m["images_removed"] = images_removed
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
