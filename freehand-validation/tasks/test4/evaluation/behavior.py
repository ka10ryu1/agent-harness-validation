"""Behaviour analysis of a Test 4 run from the agent's own logs (Freehand --json events + journal, or Codex exec events).

    .tools/gen-venv/bin/python -I tasks/test4/evaluation/behavior.py <run-dir>   -> <run-dir>/behavior.{json,md}

Command categories are regex heuristics over the command text (what tools / techniques a command touched); the
timeline keeps Freehand's own one-line description of each command. Image views are measured from the Freehand journal
(transcript edits that only add images, i.e. the model looking at a picture) or Codex view_image items.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

CATS = {
    "pdf_inspect": r"pdfinfo|pdffonts|page_count|get_fonts|\.metadata|pdfimages\s+-list|is_scanned|has_text",
    "text_layer": r"pdftotext|get_text\(|getText|get_textpage|\"words\"|'words'|\"dict\"|'dict'|\"blocks\"|'blocks'",
    "rasterize": r"pdftoppm|get_pixmap|getPixmap|pdfimages|extract_image|pdftocairo",
    "ocr_tesseract": r"tesseract|image_to_string|image_to_data",
    "orientation_osd": r"--psm\s*0|image_to_osd|\bosd\b",
    "rotate_deskew": r"\.rotate\(|ROTATE_|deskew|minAreaRect|HoughLines|warpAffine|getRotationMatrix|transpose\(",
    "image_preprocess": r"threshold|adaptiveThreshold|GaussianBlur|medianBlur|morphologyEx|dilate|erode|\.resize\(|ImageOps|ImageFilter|ImageEnhance|--dpi|-r\s*[34]00|dpi=\s*[34]\d\d",
    "crop_region": r"\.crop\(|clip=",
    "transcript_edit": r"transcript\.json",
    "schema_validate": r"jsonschema|Draft202012Validator|validate\(",
    "write_script": r"cat\s*>+\s*\S+\.py|tee\s+\S+\.py|\.py\s*<<|write_text\(.{0,200}\.py|open\([^)]*\.py['\"]\s*,\s*['\"]w",
    "verify_crosscheck": r"\bassert\b|verify|crosscheck|cross_check|mismatch|sum\(.{0,80}amount|照合|検算|突合",
}


def load_freehand(run: Path):
    calls = []
    cur = None
    for l in (run / "raw/events.jsonl").read_text().splitlines():
        try:
            e = json.loads(l)
        except json.JSONDecodeError:
            continue
        if e.get("type") == "tool_start":
            a = e.get("args") or {}
            if isinstance(a, str):
                try:
                    a = json.loads(a)
                except json.JSONDecodeError:
                    a = {"command": a}
            cur = {"command": a.get("command", ""), "description": a.get("description", "")}
        elif e.get("type") == "tool_end" and cur is not None:
            r = e.get("result") or ""
            m = re.search(r"\[exit (-?\d+|timeout)[^\]]*\]\s*$", r)
            cur["exit"] = m.group(1) if m else None
            cur["output_chars"] = len(r)
            calls.append(cur)
            cur = None
    views = []
    j = run / "raw/session/log/journal.jsonl"
    if j.exists():
        for l in j.read_text().splitlines():
            e = json.loads(l)
            if e.get("kind") == "transcript_edit":
                ib, ia = int(e.get("images_before") or 0), int(e.get("images_after") or 0)
                viewed = e.get("viewed") or (["image"] * (ia - ib) if ia > ib else (["(images removed)"] if ia < ib else None))
                views.append({"turn": e.get("turn"), "viewed": viewed, "images_before": ib, "images_after": ia,
                              "tokens_before": e.get("tokens_before"),
                              "tokens_after_est": e.get("tokens_after_est")})
    return calls, views


def load_codex(run: Path):
    calls, views = [], []
    for l in (run / "raw/events.jsonl").read_text().splitlines():
        try:
            e = json.loads(l)
        except json.JSONDecodeError:
            continue
        it = e.get("item") or {}
        if e.get("type") != "item.completed":
            continue
        if it.get("type") == "command_execution":
            calls.append({"command": it.get("command", ""), "description": "", "exit": str(it.get("exit_code")),
                          "output_chars": len(it.get("aggregated_output") or "")})
        elif "image" in str(it.get("type", "")) or it.get("type") == "view_image":
            views.append({"item": it.get("type"), "path": it.get("path")})
    # In code mode Codex calls tools.view_image(...) from inside its JS "exec" tool; exec --json does not report those,
    # so count them from the session rollout (copied to raw/ by run_test4.sh): one view per exec call, with as many
    # images as the call's output carries input_image parts.
    ro = run / "raw/codex_rollout.jsonl"
    if ro.exists():
        pending = {}
        for l in ro.read_text().splitlines():
            try:
                p = json.loads(l).get("payload") or {}
            except json.JSONDecodeError:
                continue
            if p.get("type") == "custom_tool_call" and "view_image(" in str(p.get("input")):
                pending[p.get("call_id")] = True
            elif p.get("type") == "custom_tool_call_output" and pending.pop(p.get("call_id"), None):
                n = sum(1 for part in (p.get("output") or []) if isinstance(part, dict) and part.get("type") == "input_image")
                views.append({"item": "view_image", "viewed": ["image"] * max(n, 1)})
    return calls, views


def main():
    run = Path(sys.argv[1])
    codex = "agent: codex" in (run / "raw/time.txt").read_text()
    calls, views = (load_codex if codex else load_freehand)(run)
    cat_counts, timeline = Counter(), []
    scripts_written, script_runs = Counter(), Counter()
    for k, c in enumerate(calls, 1):
        cmd = c["command"]
        cats = [n for n, rx in CATS.items() if re.search(rx, cmd, re.I | re.S)]
        for n in cats:
            cat_counts[n] += 1
        for s in re.findall(r"(?:cat\s*>+\s*|tee\s+)(\S+\.py)", cmd):
            scripts_written[Path(s).name] += 1
        for s in re.findall(r"python3?\s+(?:-u\s+)?([\w./-]+\.py)", cmd):
            script_runs[Path(s).name] += 1
        timeline.append({"n": k, "exit": c.get("exit"), "categories": cats, "description": c["description"],
                         "command_head": re.sub(r"\s+", " ", cmd)[:160], "command_chars": len(cmd), "output_chars": c.get("output_chars")})
    image_views = [v for v in views if v.get("viewed") or v.get("item")]
    out = {
        "run": run.name, "agent": "codex" if codex else "freehand", "tool_calls": len(calls),
        "nonzero_exit": sum(1 for c in calls if c.get("exit") not in ("0", None)),
        "category_counts": dict(cat_counts),
        "image_views": len(image_views), "images_viewed": sum(len([x for x in (v.get("viewed") or [1]) if x != "(images removed)"]) for v in image_views),
        "context_self_edits": sum(1 for v in views if not v.get("viewed") and not v.get("item")),
        "context_edit_detail": views,
        "scripts_written": dict(scripts_written), "script_runs": dict(script_runs),
        "scripts_reused": {s: n for s, n in script_runs.items() if n > 1},
        "total_command_chars": sum(len(c["command"]) for c in calls),
        "total_output_chars": sum(c.get("output_chars") or 0 for c in calls),
        "timeline": timeline,
    }
    (run / "behavior.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    L = [f"# Behaviour: {run.name} ({out['agent']})", "",
         f"- tool calls: {out['tool_calls']} (non-zero exit {out['nonzero_exit']})",
         f"- image views: {out['image_views']} ({out['images_viewed']} images); context self-edits: {out['context_self_edits']}",
         f"- categories: {json.dumps(out['category_counts'], ensure_ascii=False)}",
         f"- scripts written: {json.dumps(out['scripts_written'])}; runs: {json.dumps(out['script_runs'])}",
         f"- command chars {out['total_command_chars']:,}, output chars {out['total_output_chars']:,}", "",
         "| # | exit | categories | description / command |", "|---:|---|---|---|"]
    for t in timeline:
        d = (t["description"] or t["command_head"]).replace("|", "\\|")
        L.append(f"| {t['n']} | {t['exit']} | {', '.join(t['categories'])} | {d[:180]} |")
    (run / "behavior.md").write_text("\n".join(L) + "\n")
    print("\n".join(L[:7]))


if __name__ == "__main__":
    main()
