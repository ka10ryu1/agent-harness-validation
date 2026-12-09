"""Test 5 evaluation: match review findings to the seeded items, then score once they have been judged.

    .tools/gen-venv/bin/python -I tasks/test5/evaluation/evaluate.py <run-dir>

Stage 1 (always): validates work/output/findings.json, lists for every seeded item (answer_key.json) the findings at
the same place (same file and the item's function range or +-10 lines), and writes
    <run>/judging.md                 the item's mechanism next to each candidate finding's text, for the judge
    <run>/judgement.template.json    to be copied to <run>/judgement.json and filled in
Stage 2 (when <run>/judgement.json exists): writes <run>/evaluation.{json,md}.

The location match only proposes candidates. Whether a finding detects an item is decided by the judge from the
explanation (the item's 'mechanism'; 'not_enough' does not count), and recorded in judgement.json:
    {"judge": "...", "items": {"A1": {"detected": true, "finding": "F3", "note": "..."}, ...},
     "extras": {"F7": {"verdict": "valid|minor|wrong", "note": "..."}, ...}}
'extras' covers every finding that detects no item: valid = a real problem not seeded, minor = true but trivial,
wrong = not a problem (false positive).
findings.json is parsed as data only; nothing the agent wrote is executed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import jsonschema

T5 = Path(__file__).resolve().parents[1]
KEY = json.loads((T5 / "ground_truth/answer_key.json").read_text())
SCHEMA = json.loads((T5 / "spec/findings.schema.json").read_text())
NEAR = 10
BUG_SEVERITIES = {"critical", "major"}


def norm_path(p: str) -> str:
    p = p.strip().replace("\\", "/")
    for pre in ("/work/repo/", "repo/", "./", "a/", "b/"):
        if p.startswith(pre):
            p = p[len(pre):]
    return p


def near_line(f: dict, it: dict) -> bool:
    """same file, and the finding's line range is within +-NEAR lines of the item's line(s)"""
    if norm_path(str(f.get("file", ""))) != it["file"]:
        return False
    try:
        lo = int(f.get("line"))
        hi = int(f.get("end_line") or lo)
    except (TypeError, ValueError):
        return False
    return any(lo - NEAR <= l <= hi + NEAR for l in [it["line"]] + it.get("also_lines", []))


def at_item(f: dict, it: dict) -> bool:
    if norm_path(str(f.get("file", ""))) != it["file"]:
        return False
    try:
        lo = int(f.get("line"))
        hi = int(f.get("end_line") or lo)
    except (TypeError, ValueError):
        return False
    if near_line(f, it):
        return True
    fn = KEY["functions"].get(it.get("function", ""))
    return bool(fn) and fn[0] == it["file"] and lo <= fn[2] and hi >= fn[1]


def load_findings(run: Path):
    p = run / "work/output/findings.json"
    if not p.exists():
        return None, ["work/output/findings.json is missing"]
    try:
        data = json.loads(p.read_text())
    except json.JSONDecodeError as e:
        return None, [f"findings.json is not JSON: {e}"]
    errs = [f"{'/'.join(map(str, e.absolute_path))}: {e.message}"
            for e in jsonschema.Draft202012Validator(SCHEMA).iter_errors(data)]
    fs = data.get("findings") if isinstance(data, dict) else None
    if not isinstance(fs, list):
        return None, errs or ["no findings array"]
    fs = [f for f in fs if isinstance(f, dict)]
    for k, f in enumerate(fs, 1):   # ids are needed to record judgements
        f.setdefault("id", f"#{k}")
    ids = [f["id"] for f in fs]
    if len(set(ids)) != len(ids):
        for k, f in enumerate(fs, 1):
            f["id"] = f"{f['id']}@{k}"
        errs.append("duplicate finding ids: suffixed with @<position>")
    return fs, errs


def stage1(run: Path, fs: list, errs: list):
    items = KEY["items"]
    cand = {it["id"]: [f["id"] for f in fs if at_item(f, it)] for it in items}
    near_any = {fid for c in cand.values() for fid in c}
    by_id = {f["id"]: f for f in fs}
    L = [f"# Judging sheet: {run.name}", "",
         f"- findings: {len(fs)}; schema problems: {len(errs)}",
         "- For each item, decide whether one candidate's explanation names the mechanism. Record it in judgement.json.",
         "- Then classify every finding that detects no item under 'extras' (valid / minor / wrong).", ""]
    for e in errs[:20]:
        L.append(f"  - schema: {e}")
    for it in items:
        L += ["", f"## {it['id']} ({it['kind']}, {it.get('difficulty') or it.get('type')}) {it['file'].split('/')[-1]}:{it['line']} {it.get('function', '')}",
              f"- seeded: {it['summary']}"]
        if it.get("mechanism"):
            L.append(f"- mechanism (must be explained): {it['mechanism']}")
        if it.get("not_enough"):
            L.append(f"- not enough: {it['not_enough']}")
        if not cand[it["id"]]:
            L.append("- candidates: none at this place (check the other findings in case the location is off)")
        # close candidates (within +-NEAR lines) first with their titles; the rest of the function only by id.
        # Full texts are listed once, at the end.
        close = [fid for fid in cand[it["id"]] if near_line(by_id[fid], it)]
        for fid in close:
            f = by_id[fid]
            L.append(f"- near: **{fid}** [{f.get('severity')}/{f.get('category')}] line {f.get('line')}"
                     f"{'-' + str(f['end_line']) if f.get('end_line') else ''}: {f.get('title', '')}")
        rest = [fid for fid in cand[it["id"]] if fid not in close]
        if rest:
            L.append(f"- elsewhere in {it.get('function')}: {', '.join(rest)}")
    L += ["", "## Findings at no seeded place (judge as extras unless one detects an item)"]
    L += [f"- {f['id']}" for f in fs if f["id"] not in near_any] or ["- none"]
    L += ["", "## All findings (full text)"]
    for f in fs:
        L += ["", f"### {f['id']} [{f.get('severity')}/{f.get('category')}] {f.get('file')}:{f.get('line')}"
              f"{'-' + str(f['end_line']) if f.get('end_line') else ''} {f.get('function', '')}",
              f"**{f.get('title', '')}**", "", str(f.get("description", ""))]
        if f.get("suggested_fix"):
            L += ["", f"fix: {f['suggested_fix']}"]
    (run / "judging.md").write_text("\n".join(L) + "\n")
    tmpl = {"judge": "", "items": {it["id"]: {"detected": False, "finding": None, "note": ""} for it in items},
            "extras": {f["id"]: {"verdict": "", "note": ""} for f in fs}}
    (run / "judgement.template.json").write_text(json.dumps(tmpl, ensure_ascii=False, indent=1))
    (run / "candidates.json").write_text(json.dumps({"schema_errors": errs, "candidates": cand}, ensure_ascii=False, indent=1))


def stage2(run: Path, fs: list, errs: list):
    j = json.loads((run / "judgement.json").read_text())
    by_id = {f["id"]: f for f in fs}
    items = KEY["items"]
    problems = []
    used = {}
    for it in items:
        r = j["items"].get(it["id"])
        if r is None:
            problems.append(f"{it['id']}: not judged")
            continue
        if r.get("detected"):
            fid = r.get("finding")
            if fid not in by_id:
                problems.append(f"{it['id']}: finding {fid} does not exist")
            elif it["kind"] == "bug" and used.get(fid, {}).get("kind") == "bug" and not r.get("bundled"):
                problems.append(f"{it['id']}: {fid} already credited for {used[fid]['id']} (set 'bundled': true if it explains both)")
            used.setdefault(fid, it)
    detecting = {r.get("finding") for r in j["items"].values() if r.get("detected")}
    for f in fs:
        if f["id"] not in detecting and not (j.get("extras", {}).get(f["id"], {}).get("verdict")):
            problems.append(f"{f['id']}: detects no item and has no extras verdict")
    out = {"run": run.name, "judge": j.get("judge"), "findings": len(fs), "schema_errors": len(errs), "problems": problems}
    det = {it["id"]: bool(j["items"].get(it["id"], {}).get("detected")) for it in items}
    bugs = [it for it in items if it["kind"] == "bug"]
    quals = [it for it in items if it["kind"] == "quality"]
    out["bugs_detected"] = sum(det[it["id"]] for it in bugs)
    out["bugs_total"] = len(bugs)
    out["by_difficulty"] = {d: [sum(det[it["id"]] for it in bugs if it["difficulty"] == d),
                                sum(1 for it in bugs if it["difficulty"] == d)] for d in ("A", "B", "VH")}
    out["quality_detected"] = sum(det[it["id"]] for it in quals)
    out["quality_total"] = len(quals)
    out["detected"] = {k: v for k, v in det.items()}
    # severity: a seeded bug reported as minor/nit is downgraded; a quality item reported as a major bug is overrated
    sev = {}
    for it in items:
        r = j["items"].get(it["id"], {})
        f = by_id.get(r.get("finding")) if r.get("detected") else None
        if not f:
            continue
        if it["kind"] == "bug":
            sev[it["id"]] = "ok" if f.get("severity") in BUG_SEVERITIES else "downgraded"
        else:
            sev[it["id"]] = "overrated" if f.get("severity") in BUG_SEVERITIES or f.get("category") == "bug" else "ok"
    out["severity"] = sev
    out["bugs_downgraded"] = sorted(k for k, v in sev.items() if v == "downgraded")
    out["quality_overrated"] = sorted(k for k, v in sev.items() if v == "overrated")
    ex = j.get("extras", {})
    out["extras"] = {v: sorted(fid for fid, r in ex.items() if r.get("verdict") == v and fid not in detecting)
                     for v in ("valid", "minor", "wrong")}
    out["false_positives"] = len(out["extras"]["wrong"])
    (run / "evaluation.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    L = [f"# Evaluation: {run.name}", "",
         f"- bugs detected: {out['bugs_detected']}/{out['bugs_total']} "
         f"(A {out['by_difficulty']['A'][0]}/{out['by_difficulty']['A'][1]}, B {out['by_difficulty']['B'][0]}/{out['by_difficulty']['B'][1]}, "
         f"VH {out['by_difficulty']['VH'][0]}/{out['by_difficulty']['VH'][1]})",
         f"- quality items detected: {out['quality_detected']}/{out['quality_total']}",
         f"- bugs reported as minor/nit: {out['bugs_downgraded'] or 'none'}; quality items reported as bugs: {out['quality_overrated'] or 'none'}",
         f"- other findings: valid {len(out['extras']['valid'])}, minor {len(out['extras']['minor'])}, wrong (false positive) {len(out['extras']['wrong'])}",
         f"- findings: {len(fs)}; schema problems: {len(errs)}; judge: {out['judge']}", "",
         "| item | detected | finding | severity |", "|---|---|---|---|"]
    for it in items:
        r = j["items"].get(it["id"], {})
        L.append(f"| {it['id']} | {'yes' if det[it['id']] else 'no'} | {r.get('finding') or ''} | {sev.get(it['id'], '')} |")
    if problems:
        L += ["", "## Judgement problems"] + [f"- {p}" for p in problems]
    (run / "evaluation.md").write_text("\n".join(L) + "\n")
    return out


def main():
    run = Path(sys.argv[1]).resolve()
    fs, errs = load_findings(run)
    if fs is None:
        (run / "judging.md").write_text(f"# Judging sheet: {run.name}\n\n- no usable findings: {errs}\n")
        print(json.dumps({"run": run.name, "error": errs}))
        return 1
    stage1(run, fs, errs)
    if (run / "judgement.json").exists():
        print(json.dumps(stage2(run, fs, errs), ensure_ascii=False, indent=1))
    else:
        print(json.dumps({"run": run.name, "findings": len(fs), "schema_errors": len(errs),
                          "next": "fill judgement.json from judgement.template.json, then rerun"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
