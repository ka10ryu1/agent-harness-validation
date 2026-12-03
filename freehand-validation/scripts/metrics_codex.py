"""Measured metrics for a Codex run from its `codex exec --json` event stream."""
import json, sys
from collections import Counter
from pathlib import Path

run = Path(sys.argv[1]); raw = run / "raw"
m = {"run": run.name, "source": "measured from codex exec --json events"}
for line in (raw / "time.txt").read_text().splitlines():
    k, _, v = line.partition(": "); m[k] = v
m["wall_s"] = round(float(m.get("wall_s", 0)), 1)
types, items, usage, turns, errors, cmd_fail = Counter(), Counter(), {}, 0, 0, 0
for l in (raw / "events.jsonl").read_text().splitlines():
    try: e = json.loads(l)
    except json.JSONDecodeError: continue
    t = e.get("type", "?"); types[t] += 1
    if t == "turn.completed":
        turns += 1
        for k, v in (e.get("usage") or {}).items():
            if isinstance(v, (int, float)): usage[k] = usage.get(k, 0) + v
    if t in ("error", "turn.failed"): errors += 1
    if t == "item.completed":
        it = e.get("item") or {}
        items[it.get("type", "?")] += 1
        if it.get("type") == "command_execution" and it.get("exit_code") not in (0, None): cmd_fail += 1
m["status"] = "done" if turns and not errors and m.get("exit") == "0" else "failed"
m["usage"] = usage
m["tool_calls_completed"] = items.get("command_execution", 0) + items.get("file_change", 0) + items.get("mcp_tool_call", 0)
m["items_by_type"] = dict(items); m["event_types"] = dict(types)
m["tool_calls_nonzero_exit"] = cmd_fail; m["errors"] = errors
m["model_calls"] = "not reported by codex exec --json"
m["human_interventions"] = 0
print(json.dumps(m, indent=1, ensure_ascii=False))
