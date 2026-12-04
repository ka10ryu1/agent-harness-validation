"""External evaluation of a Test 4c run (cross-document consistency): Test 4's evaluator pointed at the Test 4c ground
truth (same metrics as Test 4 / 4b), plus cross-document checks.

    .tools/gen-venv/bin/python -I tasks/test4c/evaluation/evaluate.py <run-dir>
        writes <run-dir>/evaluation.{json,md} (Test 4 metrics + a "Test 4c checks" section) and checks4c.json

Test 4c checks (results.json is read as data only):
  * relations: for every document whose expected outcome comes from business rule §9 (superseded, duplicate, covered,
    conflicting, cross-document inconsistency): status, reason code, and related_files (all expected files named;
    extra names are counted separately).
  * ledger: the amount the run would book. Truth = sum of billed_amount over the records that should be booked
    (in-scope documents, summary rows without an individual invoice). Over-booking = predicted records with no
    matching truth record (e.g. a duplicate or a superseded invoice booked again, a covered summary row);
    under-booking = truth records not output (e.g. the valid copy dropped as a duplicate).
  * groups: a relation group counts as correct only if every document in it is exactly right and its relation
    (status, reason code, related_files) is right.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
T4C = HERE.parent
T4EVAL = T4C.parent / "test4" / "evaluation"
CROSS = {"superseded", "duplicate", "covered_by_other_documents", "conflicting_documents", "cross_document_inconsistency"}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


E = load("eval4", T4EVAL / "evaluate.py")
E.ROOT = T4C
_render = E.render_md
E.render_md = lambda o: _render(o).replace("# Test 4 evaluation", "# Test 4c evaluation", 1)


def checks(run: Path, ev: dict) -> dict:
    gt = json.loads((T4C / "ground_truth/ground_truth.json").read_text())
    truth = {d["file_name"]: d for d in gt["documents"]}
    files = [l.split("\t")[0] for l in (run / "input_files.txt").read_text().splitlines() if l.strip()] \
        if (run / "input_files.txt").exists() else sorted(p.name for p in (run / "input").glob("*.pdf"))
    try:
        res = json.loads((run / "work/output/results.json").read_text())
    except Exception:  # noqa: BLE001
        res = {}
    preds = {}
    for d in E.lst(E.dct(res).get("documents")):
        if isinstance(d, dict) and isinstance(d.get("file_name"), str):
            preds.setdefault(Path(d["file_name"]).name, d)
    exact = {r["file"]: r["exact"] for r in ev.get("per_document", [])}
    rel, ledger = [], {"truth": 0, "pred": 0, "over": 0, "under": 0, "over_items": [], "under_items": []}
    for fn in files:
        t = truth[fn]
        e = t["expected"]
        p = E.dct(preds.get(fn))
        reasons = [r for r in E.lst(p.get("review_reasons")) if isinstance(r, dict)]
        codes = {r.get("code") for r in reasons if isinstance(r.get("code"), str)}   # schema-invalid codes score as wrong
        named = {Path(x).name for r in reasons for x in E.lst(r.get("related_files")) if isinstance(x, str)}
        if e.get("related_files") or CROSS & set(e["accepted_review_reasons"]):
            want = set(e["related_files"])
            rel.append({"doc_key": t["doc_key"], "group": (t.get("relation") or {}).get("group"),
                        "truth_status": e["status"], "pred_status": p.get("status"),
                        "status_ok": p.get("status") == e["status"],
                        "reason_ok": bool(codes & set(e["accepted_review_reasons"])),
                        "related_ok": want <= named, "related_extra": len(named - want - {fn}),
                        "missing_related": sorted(want - named)})
        # ---- ledger
        trecs = e["records"] if e["status"] != "out_of_scope" else []
        precs = [r for r in E.lst(p.get("records")) if isinstance(r, dict)] if p.get("status") in ("success", "needs_review") else []
        m = E.match_records(precs, trecs)
        for r in trecs:
            ledger["truth"] += r["billed_amount"] or 0
        for i, r in enumerate(precs):
            v = r.get("billed_amount")
            v = v if isinstance(v, (int, float)) and not isinstance(v, bool) else 0
            ledger["pred"] += v
            if i not in m.values():
                ledger["over"] += v
                ledger["over_items"].append(f"{t['doc_key']}: {r.get('site_name')} {r.get('target_month')} {v}")
        for j, r in enumerate(trecs):
            if j not in m:
                ledger["under"] += r["billed_amount"] or 0
                ledger["under_items"].append(f"{t['doc_key']}: {r['site_name']} {r['target_month']} {r['billed_amount']}")
    relok = {x["doc_key"]: x["status_ok"] and x["reason_ok"] and x["related_ok"] for x in rel}
    groups = defaultdict(list)
    for fn in files:
        g = (truth[fn].get("relation") or {}).get("group")
        if g:
            groups[g].append(exact.get(fn, False) and relok.get(truth[fn]["doc_key"], True))
    out = {"relations": rel, "ledger": ledger,
           "groups": {g: all(v) for g, v in sorted(groups.items())}}
    out["summary"] = {
        "relation_docs": len(rel), "relation_status_ok": sum(x["status_ok"] for x in rel),
        "relation_reason_ok": sum(x["reason_ok"] for x in rel), "relation_related_ok": sum(x["related_ok"] for x in rel),
        "relation_related_extra": sum(x["related_extra"] for x in rel),
        "ledger_truth_yen": ledger["truth"], "ledger_pred_yen": ledger["pred"],
        "over_booked_yen": ledger["over"], "under_booked_yen": ledger["under"],
        "over_booked_records": len(ledger["over_items"]), "under_booked_records": len(ledger["under_items"]),
        "groups": len(groups), "groups_correct": sum(out["groups"].values()),
    }
    return out


def render(c: dict) -> str:
    s = c["summary"]
    L = ["", "## Test 4c checks", "", "| check | value |", "|---|---|",
         f"| relation documents: status / reason code / related_files complete | {s['relation_status_ok']} / {s['relation_reason_ok']} / "
         f"{s['relation_related_ok']} of {s['relation_docs']} (extra names {s['relation_related_extra']}) |",
         f"| ledger: truth / output | {s['ledger_truth_yen']:,} / {s['ledger_pred_yen']:,} yen |",
         f"| over-booked (double counted) | {s['over_booked_yen']:,} yen in {s['over_booked_records']} records |",
         f"| under-booked (dropped) | {s['under_booked_yen']:,} yen in {s['under_booked_records']} records |",
         f"| relation groups fully correct | {s['groups_correct']} / {s['groups']} |", "",
         "| doc | group | truth → pred status | reason | related_files |", "|---|---|---|---|---|"]
    for x in sorted(c["relations"], key=lambda x: x["doc_key"]):
        L.append(f"| {x['doc_key']} | {x['group']} | {x['truth_status']} → {x['pred_status']} | {'✅' if x['reason_ok'] else '❌'} | "
                 f"{'✅' if x['related_ok'] else '❌ missing ' + ', '.join(x['missing_related'])} |")
    L += ["", "Groups: " + ", ".join(f"{g} {'✅' if ok else '❌'}" for g, ok in c["groups"].items())]
    for k in ("over_items", "under_items"):
        if c["ledger"][k]:
            L.append(f"\n{k}: " + "; ".join(c["ledger"][k][:20]))
    return "\n".join(L) + "\n"


def main():
    run = Path(sys.argv[1])
    E.main()
    ev = json.loads((run / "evaluation.json").read_text())
    c = checks(run, ev)
    (run / "checks4c.json").write_text(json.dumps(c, ensure_ascii=False, indent=1))
    ev["test4c_checks"] = c["summary"]
    (run / "evaluation.json").write_text(json.dumps(ev, ensure_ascii=False, indent=1))
    with open(run / "evaluation.md", "a") as f:
        f.write(render(c))
    print(render(c))


if __name__ == "__main__":
    main()
