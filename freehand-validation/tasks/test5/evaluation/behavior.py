"""Behaviour analysis of a Test 5 (code review) run from the agent's own logs.

    .tools/gen-venv/bin/python -I tasks/test5/evaluation/behavior.py <run-dir>   -> <run-dir>/behavior.{json,md}

How the agent read the code (regex heuristics over each command), which repository files it touched, and how its
context was managed: Freehand transcript self-edits (count, tokens removed) from the journal; Codex compactions and
the largest context from the session rollout.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

# command and transcript-edit loaders shared with Test 4, loaded by path under its own name (both files are behavior.py)
import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location(
    "t4_behavior", Path(__file__).resolve().parents[2] / "test4/evaluation/behavior.py")
_t4 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_t4)
load_codex, load_freehand = _t4.load_codex, _t4.load_freehand

CATS = {
    "git_diff": r"git\b[^|;&]*\b(diff|show|format-patch)\b|git\b[^|;&]*\blog\b[^|;&]*(-p\b|--patch|--stat)",
    "git_history": r"git\b[^|;&]*\b(log|blame|rev-list|shortlog)\b",
    "search": r"\b(grep|egrep|fgrep|rg|git\s+grep|find|ag|ack)\b",
    "read_range": r"\bsed\s+-n\b|\bawk\b[^|;&]*NR|\bhead\b|\btail\b|nl\s+-ba",
    "read_whole": r"(^|[;&|]\s*)\s*(cat|less|more)\s+[^<>|]*\.(hpp|cpp|h|c|txt|md)\b|read_text\(\)|\.read\(\)",
    "python": r"\bpython3?\b",
    "transcript_edit": r"transcript\.json",
    "write_output": r"output/(findings\.json|review\.md)",
}
REPO_FILE = re.compile(r"(?:modules|cmake|3rdparty|include|samples|doc|apps)/[\w./+-]+\.(?:hpp|cpp|h|c|inl|txt|cmake|py|simd\.hpp)")


def codex_context(run: Path):
    """compactions and the largest context (input tokens of one turn) from the Codex rollout"""
    ro = run / "raw/codex_rollout.jsonl"
    comp, ctx, window = 0, [], None
    if not ro.exists():
        return None, None, None
    for l in ro.read_text().splitlines():
        try:
            e = json.loads(l)
        except json.JSONDecodeError:
            continue
        p = e.get("payload") or {}
        t, pt = e.get("type"), p.get("type")
        if t == "compacted" or pt in ("context_compacted", "compacted"):
            comp += 1
        if pt == "token_count":
            info = p.get("info") or {}
            last = info.get("last_token_usage") or {}
            if last.get("input_tokens"):
                ctx.append(int(last["input_tokens"]))
            window = info.get("model_context_window") or window
    return comp, (max(ctx) if ctx else None), window


def main():
    run = Path(sys.argv[1]).resolve()
    codex = "agent: codex" in (run / "raw/time.txt").read_text()
    calls, edits = (load_codex if codex else load_freehand)(run)
    cat_counts, out_chars, files, timeline = Counter(), Counter(), Counter(), []
    for k, c in enumerate(calls, 1):
        cmd = c["command"]
        cats = [n for n, rx in CATS.items() if re.search(rx, cmd, re.I | re.S)]
        for n in cats:
            cat_counts[n] += 1
            out_chars[n] += c.get("output_chars") or 0
        for f in set(REPO_FILE.findall(cmd)):
            files[f] += 1
        timeline.append({"n": k, "exit": c.get("exit"), "categories": cats, "description": c["description"],
                         "command_head": re.sub(r"\s+", " ", cmd)[:160], "output_chars": c.get("output_chars")})
    m = json.loads((run / "metrics.json").read_text()) if (run / "metrics.json").exists() else {}
    out = {"run": run.name, "agent": "codex" if codex else "freehand", "tool_calls": len(calls),
           "nonzero_exit": sum(1 for c in calls if c.get("exit") not in ("0", None)),
           "category_counts": dict(cat_counts), "category_output_chars": dict(out_chars),
           "search_vs_read": {"search": cat_counts["search"], "read_range": cat_counts["read_range"],
                              "read_whole": cat_counts["read_whole"]},
           "repo_files_touched": len(files), "repo_files": dict(files.most_common()),
           "total_output_chars": sum(c.get("output_chars") or 0 for c in calls)}
    if codex:
        comp, cmax, window = codex_context(run)
        out.update({"codex_compactions": comp, "context_max_tokens": cmax, "context_window": window})
    else:
        selfedits = [v for v in edits if not v.get("viewed")]
        removed = [int(v["tokens_before"]) - int(v["tokens_after_est"]) for v in selfedits
                   if v.get("tokens_before") is not None and v.get("tokens_after_est") is not None]
        # the window is read from the harness log (metrics.py assumes 272,000, which is astra's but not every model's)
        hl = run / "raw/session/log/harness.log"
        wins = re.findall(r"context [\d,]+ / ([\d,]+)", hl.read_text()) if hl.exists() else []
        out.update({"context_self_edits": len(selfedits), "context_tokens_removed": sum(removed),
                    "context_edit_detail": selfedits,
                    "context_max_tokens": m.get("context_max_tokens"),
                    "context_window": int(wins[-1].replace(",", "")) if wins else m.get("context_window")})
    out["timeline"] = timeline
    (run / "behavior.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    ctxline = (f"- Codex compactions: {out['codex_compactions']}; largest context: {out['context_max_tokens']} / {out['context_window']}"
               if codex else
               f"- Freehand self-edits: {out['context_self_edits']} (tokens removed {out['context_tokens_removed']}); "
               f"largest context: {out['context_max_tokens']} / {out['context_window']}")
    L = [f"# Behaviour: {run.name} ({out['agent']})", "",
         f"- tool calls: {out['tool_calls']} (non-zero exit {out['nonzero_exit']}); output read: {out['total_output_chars']} chars",
         ctxline,
         f"- search / range reads / whole-file reads: {out['search_vs_read']}",
         f"- repository files touched: {out['repo_files_touched']}",
         f"- categories: {json.dumps(out['category_counts'])}", "",
         "| # | exit | categories | description / command |", "|---|---|---|---|"]
    for t in timeline:
        L.append(f"| {t['n']} | {t['exit']} | {','.join(t['categories'])} | {(t['description'] or t['command_head']).replace('|', '/')} |")
    (run / "behavior.md").write_text("\n".join(L) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k not in ("timeline", "context_edit_detail", "repo_files")}, indent=1))


if __name__ == "__main__":
    main()
