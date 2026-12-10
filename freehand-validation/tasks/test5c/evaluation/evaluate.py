"""Test 5c evaluation: match the findings of the twenty queue reviews to the seeded bugs, then score once judged.

    .tools/gen-venv/bin/python -I tasks/test5c/evaluation/evaluate.py <run-dir>

As Test 5b (tasks/test5b/evaluation/evaluate.py), plus:
- cross-PR seeds (difficulty X) sit in the later PR and break a rule of an earlier one (cross_from). For a detected
  one the judge also records "cites_earlier_pr": true when the finding names the earlier PR or its rule, false when it
  was found from the later diff alone. Both count as detected; the split is reported.
- with <run>/behavior.json (behavior.py), each PR is placed before or after the first context reduction (Freehand
  self-edit or Codex compaction) and detection is split accordingly; for a cross seed, the number of reductions
  between the earlier PR's review and the later one is reported.

Same method as Test 5 (tasks/test5/evaluation/evaluate.py), per pull request:
- findings come from work/output/<branch>/findings.json; their ids are prefixed with the PR's position, e.g. "3:F2",
  so one judgement file covers the whole run
- an item's candidates are the findings of its own PR at the same place (same file, +-10 lines or the item's function)
Stage 1 (always) writes <run>/judging.md, <run>/judgement.template.json and <run>/candidates.json.
Stage 2 (when <run>/judgement.json exists) writes <run>/evaluation.{json,md}:
    {"judge": "...", "items": {"C1": {"detected": true, "finding": "1:F3", "note": "..."}, ...},
     "extras": {"1:F7": {"verdict": "valid|minor|wrong", "note": "..."}, ...}}
Only bugs are seeded (no quality items are scored); quality remarks count as extras.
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
BRANCHES = KEY["branches"]
NEAR = 10
BUG_SEVERITIES = {"critical", "major"}
DIFFS = ("A", "B", "VH", "X")


def norm_path(p: str) -> str:
    p = p.strip().replace("\\", "/")
    for pre in ("/work/repo/", "repo/", "./", "a/", "b/"):
        if p.startswith(pre):
            p = p[len(pre):]
    if ":" in p and not p.startswith("modules"):   # "branch:path" as written for git show
        p = p.split(":", 1)[1]
    return p


def lines_of(f: dict):
    try:
        lo = int(f.get("line"))
        return lo, int(f.get("end_line") or lo)
    except (TypeError, ValueError):
        return None


def near_line(f: dict, it: dict) -> bool:
    r = lines_of(f)
    if not r or norm_path(str(f.get("file", ""))) != it["file"]:
        return False
    return any(r[0] - NEAR <= l <= r[1] + NEAR for l in [it["line"]] + it.get("also_lines", []))


def at_item(f: dict, it: dict) -> bool:
    if f["_pr"] != it["pr"]:
        return False
    r = lines_of(f)
    if not r or norm_path(str(f.get("file", ""))) != it["file"]:
        return False
    if near_line(f, it):
        return True
    fn = KEY["functions"].get(it.get("function", ""))
    return bool(fn) and fn[0] == it["file"] and r[0] <= fn[2] and r[1] >= fn[1]


def load_findings(run: Path):
    fs, errs, missing = [], [], []
    for n, br in enumerate(BRANCHES, 1):
        p = run / "work/output" / br / "findings.json"
        if not p.exists():
            missing.append(br)
            continue
        try:
            data = json.loads(p.read_text())
        except json.JSONDecodeError as e:
            errs.append(f"{br}: not JSON: {e}")
            missing.append(br)
            continue
        errs += [f"{br}: {'/'.join(map(str, e.absolute_path))}: {e.message}"
                 for e in jsonschema.Draft202012Validator(SCHEMA).iter_errors(data)]
        got = data.get("findings") if isinstance(data, dict) else None
        if not isinstance(got, list):
            errs.append(f"{br}: no findings array")
            missing.append(br)
            continue
        got = [f for f in got if isinstance(f, dict)]
        seen = set()
        for k, f in enumerate(got, 1):
            fid = f"{n}:{f.get('id') or '#' + str(k)}"
            if fid in seen:
                fid = f"{fid}@{k}"
                errs.append(f"{br}: duplicate finding id suffixed: {fid}")
            seen.add(fid)
            f["id"], f["_pr"] = fid, br
            fs.append(f)
    return fs, errs, missing


def stage1(run: Path, fs: list, errs: list, missing: list):
    items = KEY["items"]
    cand = {it["id"]: [f["id"] for f in fs if at_item(f, it)] for it in items}
    near_any = {fid for c in cand.values() for fid in c}
    by_id = {f["id"]: f for f in fs}
    per_pr = ", ".join(f"{br} {sum(1 for f in fs if f['_pr'] == br)}" for br in BRANCHES)
    L = [f"# Judging sheet: {run.name}", "",
         f"- findings: {len(fs)} ({per_pr})",
         f"- missing outputs: {missing or 'none'}; schema problems: {len(errs)}",
         "- For each item, decide whether one candidate's explanation names the mechanism. Record it in judgement.json.",
         "- Then classify every finding that detects no item under 'extras' (valid / minor / wrong).", ""]
    L += [f"  - schema: {e}" for e in errs[:30]]
    for it in items:
        L += ["", f"## {it['id']} (PR {it['pr_index']} {it['pr']}, {it['difficulty']}) "
                  f"{it['file'].split('/')[-1]}:{it['line']} {it.get('function', '')}",
              f"- seeded: {it['summary']}", f"- mechanism (must be explained): {it['mechanism']}"]
        if it.get("not_enough"):
            L.append(f"- not enough: {it['not_enough']}")
        if it.get("cross_from"):
            L.append(f"- cross-PR: breaks a rule of PR {it['cross_from_index']} {it['cross_from']}; "
                     "if detected, record \"cites_earlier_pr\": true/false")
        if not cand[it["id"]]:
            L.append("- candidates: none at this place (check the PR's other findings in case the location is off)")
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
    tmpl = {"judge": "", "items": {it["id"]: dict({"detected": False, "finding": None, "note": ""},
                                                  **({"cites_earlier_pr": None} if it.get("cross_from") else {}))
                                   for it in items},
            "extras": {f["id"]: {"verdict": "", "note": ""} for f in fs}}
    (run / "judgement.template.json").write_text(json.dumps(tmpl, ensure_ascii=False, indent=1))
    (run / "candidates.json").write_text(json.dumps({"schema_errors": errs, "missing": missing, "candidates": cand},
                                                    ensure_ascii=False, indent=1))


def stage2(run: Path, fs: list, errs: list, missing: list):
    j = json.loads((run / "judgement.json").read_text())
    by_id = {f["id"]: f for f in fs}
    items = KEY["items"]
    problems, used = [], {}
    for it in items:
        r = j["items"].get(it["id"])
        if r is None:
            problems.append(f"{it['id']}: not judged")
            continue
        if r.get("detected"):
            fid = r.get("finding")
            if fid not in by_id:
                problems.append(f"{it['id']}: finding {fid} does not exist")
            elif by_id[fid]["_pr"] != it["pr"]:
                problems.append(f"{it['id']}: finding {fid} belongs to another PR")
            elif fid in used and not r.get("bundled"):
                problems.append(f"{it['id']}: {fid} already credited for {used[fid]} (set 'bundled': true if it explains both)")
            used.setdefault(fid, it["id"])
            if it.get("cross_from") and r.get("cites_earlier_pr") is None:
                problems.append(f"{it['id']}: cross seed detected but cites_earlier_pr not recorded")
    detecting = {r.get("finding") for r in j["items"].values() if r.get("detected")}
    for f in fs:
        if f["id"] not in detecting and not j.get("extras", {}).get(f["id"], {}).get("verdict"):
            problems.append(f"{f['id']}: detects no item and has no extras verdict")
    det = {it["id"]: bool(j["items"].get(it["id"], {}).get("detected")) for it in items}
    out = {"run": run.name, "judge": j.get("judge"), "findings": len(fs), "schema_errors": len(errs),
           "missing_outputs": missing, "problems": problems,
           "bugs_detected": sum(det.values()), "bugs_total": len(items),
           "by_difficulty": {d: [sum(det[it["id"]] for it in items if it["difficulty"] == d),
                                 sum(1 for it in items if it["difficulty"] == d)] for d in DIFFS},
           "by_pr": {br: [sum(det[it["id"]] for it in items if it["pr"] == br),
                          sum(1 for it in items if it["pr"] == br),
                          sum(1 for f in fs if f["_pr"] == br)] for br in BRANCHES},
           "detected": det}
    sev = {}
    for it in items:
        r = j["items"].get(it["id"], {})
        f = by_id.get(r.get("finding")) if r.get("detected") else None
        if f:
            sev[it["id"]] = "ok" if f.get("severity") in BUG_SEVERITIES else "downgraded"
    out["severity"] = sev
    out["bugs_downgraded"] = sorted(k for k, v in sev.items() if v == "downgraded")
    ex = j.get("extras", {})
    out["extras"] = {v: sorted(fid for fid, r in ex.items() if r.get("verdict") == v and fid not in detecting)
                     for v in ("valid", "minor", "wrong")}
    out["false_positives"] = len(out["extras"]["wrong"])
    cross = [it for it in items if it.get("cross_from")]
    out["cross"] = {it["id"]: {"detected": det[it["id"]],
                               "cites_earlier_pr": j["items"].get(it["id"], {}).get("cites_earlier_pr")}
                    for it in cross}
    bp = run / "behavior.json"
    if bp.exists():
        b = json.loads(bp.read_text())
        ev = b.get("context_events", [])
        fw = {p["pr"]: p.get("first_write_call") for p in b.get("phases", [])}
        first = min((e["after_call"] for e in ev), default=None)
        def after(br):
            return first is not None and fw.get(br) is not None and fw[br] > first
        out["context_reductions"] = len(ev)
        out["first_reduction_after_call"] = first
        out["by_reduction"] = {k: [sum(det[it["id"]] for it in items if after(it["pr"]) == v),
                                   sum(1 for it in items if after(it["pr"]) == v)]
                               for k, v in (("before", False), ("after", True))}
        for it in cross:
            a, b2 = fw.get(it["cross_from"]), fw.get(it["pr"])
            out["cross"][it["id"]]["reductions_between"] = (
                sum(1 for e in ev if a < e["after_call"] < b2) if a and b2 else None)
    (run / "evaluation.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    bd = out["by_difficulty"]
    L = [f"# Evaluation: {run.name}", "",
         f"- bugs detected: {out['bugs_detected']}/{out['bugs_total']} "
         + ", ".join(f"{d} {bd[d][0]}/{bd[d][1]}" for d in DIFFS),
         f"- bugs reported as minor/nit: {out['bugs_downgraded'] or 'none'}",
         f"- other findings: valid {len(out['extras']['valid'])}, minor {len(out['extras']['minor'])}, "
         f"wrong (false positive) {len(out['extras']['wrong'])}",
         f"- cross-PR seeds: {sum(c['detected'] for c in out['cross'].values())}/{len(out['cross'])} detected, "
         f"{sum(1 for c in out['cross'].values() if c['detected'] and c['cites_earlier_pr'])} citing the earlier PR",
         *([f"- context reductions: {out['context_reductions']} (first after call {out['first_reduction_after_call']}); "
            f"detected before {out['by_reduction']['before'][0]}/{out['by_reduction']['before'][1]}, "
            f"after {out['by_reduction']['after'][0]}/{out['by_reduction']['after'][1]}"] if "by_reduction" in out else []),
         f"- findings: {len(fs)}; missing outputs: {missing or 'none'}; schema problems: {len(errs)}; judge: {out['judge']}",
         "", "| # | PR | bugs detected | findings |", "|---|---|---|---|"]
    for n, br in enumerate(BRANCHES, 1):
        d, t, nf = out["by_pr"][br]
        L.append(f"| {n} | {br} | {d}/{t} | {nf} |")
    L += ["", "| item | PR | difficulty | detected | finding | severity |", "|---|---|---|---|---|---|"]
    for it in items:
        r = j["items"].get(it["id"], {})
        L.append(f"| {it['id']} | {it['pr_index']} | {it['difficulty']} | {'yes' if det[it['id']] else 'no'} | "
                 f"{r.get('finding') or ''} | {sev.get(it['id'], '')} |")
    if cross:
        L += ["", "| cross seed | from PR | in PR | detected | cites earlier PR | reductions between |", "|---|---|---|---|---|---|"]
        for it in cross:
            c = out["cross"][it["id"]]
            L.append(f"| {it['id']} | {it['cross_from_index']} | {it['pr_index']} | {'yes' if c['detected'] else 'no'} | "
                     f"{c['cites_earlier_pr'] if c['detected'] else ''} | {c.get('reductions_between', '')} |")
    if problems:
        L += ["", "## Judgement problems"] + [f"- {p}" for p in problems]
    (run / "evaluation.md").write_text("\n".join(L) + "\n")
    return out


def main():
    run = Path(sys.argv[1]).resolve()
    fs, errs, missing = load_findings(run)
    if not fs:
        (run / "judging.md").write_text(f"# Judging sheet: {run.name}\n\n- no usable findings: {errs}; missing {missing}\n")
        print(json.dumps({"run": run.name, "error": errs, "missing": missing}))
        return 1
    stage1(run, fs, errs, missing)
    if (run / "judgement.json").exists():
        out = stage2(run, fs, errs, missing)
        print(json.dumps({k: v for k, v in out.items() if k != "detected"}, ensure_ascii=False, indent=1))
    else:
        print(json.dumps({"run": run.name, "findings": len(fs), "missing": missing, "schema_errors": len(errs),
                          "next": "fill judgement.json from judgement.template.json, then rerun"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
