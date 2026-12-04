"""External evaluation of a Test 4d run (cross-document consistency under abstract rules), scored per CLAIM.

    .tools/gen-venv/bin/python -I tasks/test4d/evaluation/evaluate.py <run-dir>
        reads  <run-dir>/work/output/results.json (parsed as data only), <run-dir>/input_files.txt or <run-dir>/input/
        writes <run-dir>/evaluation.{json,md}

Business rule §9 of Test 4d gives only the goals, so documents may be handled in more than one correct way (e.g. which
of two identical copies is kept). The run is therefore scored on what it would BOOK:
  * booking: every record of a document whose status is "success" books its billed_amount. needs_review documents are
    "flagged" (a person checks them before booking); out_of_scope documents book nothing.
  * a predicted record is assigned to a claim by customer number + target month (+ contract number, then amount, when
    several claims share them). A booked record that matches no claim is an "unknown booking" (over-booked).
  * claim outcomes - book claims (truth: book amount X once):
        correct       exactly one booking, amount X
        double        two or more bookings (over-booked = the extra amount)
        wrong_amount  one booking with another amount (e.g. a superseded amount, arrears added)
        held          no booking, and a document carrying the claim is needs_review (unnecessary review: a cost)
        dropped       no booking and nothing flagged (silently lost)
    hold claims (truth: the documents contradict each other; must not be auto-booked):
        held          no booking, and a document carrying the claim is needs_review
        auto_booked   booked without review
        dropped       not booked and nothing flagged
  * yen: over-booked = extra bookings + amounts above X + unknown bookings; under-booked (silent) = dropped claims and
    amounts below X; auto-booked hold claims are reported separately; held book claims are "deferred" yen.
  * reading: predicted records matched to the records the document prints (any status): field accuracy, values where
    nothing is printed, evidence page, line items. Unmatched predicted records are counted.
  * relation notes: cross-document reasons (not_booked_cross_document / cross_document_conflict) that name at least one
    file of the same relation group in related_files.
  * groups: a relation group is correct when every claim in it has the correct outcome and none of its files books an
    unknown claim.
  * reference: agreement of the per-document status with Test 4c's explicit §9 (information only, not a score).
"""
from __future__ import annotations

import importlib.util
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
T4D = HERE.parent
CROSS = {"not_booked_cross_document", "cross_document_conflict"}
TITLE = "Test 4d"   # Test 4e reuses this module with its own T4D (spec), CROSS (no cross-document codes) and TITLE


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


E = load("eval4", T4D.parent / "test4" / "evaluation" / "evaluate.py")
lst, dct, eq, n_id, n_ev = E.lst, E.dct, E.eq, E.n_id, E.n_ev


def num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def main():
    run = Path(sys.argv[1])
    gt = json.loads((T4D / "ground_truth/ground_truth.json").read_text())
    truth = {d["file_name"]: d for d in gt["documents"]}
    if (run / "input_files.txt").exists():
        files = sorted(l.split("\t")[0] for l in (run / "input_files.txt").read_text().splitlines() if l.strip())
    else:
        files = sorted(p.name for p in (run / "input").glob("*.pdf"))
    fset = set(files)
    out = {"run": run.name, "files": len(files)}
    try:
        pred_all = json.loads((run / "work/output/results.json").read_text())
    except Exception as e:  # noqa: BLE001
        pred_all = None
        out["results_json_error"] = f"{type(e).__name__}: {str(e).replace(str(run), '<run>')}"
    import jsonschema
    schema = json.loads((T4D / "spec/invoice_extraction.schema.json").read_text())
    if pred_all is not None:
        errs = list(jsonschema.Draft202012Validator(schema).iter_errors(pred_all))
        out.update(schema_file_valid=not errs, schema_error_count=len(errs),
                   schema_errors_sample=[f"{'/'.join(map(str, e.absolute_path))}: {e.message[:160]}" for e in errs[:15]])
    preds = {}
    for d in lst(dct(pred_all).get("documents")):
        if isinstance(d, dict) and isinstance(d.get("file_name"), str):
            preds.setdefault(Path(d["file_name"]).name, d)
    out["documents_in_results"] = sum(f in preds for f in files)
    status = {f: dct(preds.get(f)).get("status") for f in files}

    # ---------------------------------------------------------------- claims in this run
    # A claim's truth depends on all of its documents (e.g. an original is booked only because its copy is not), so
    # a run must contain every document of a claim or none: a partial selection cannot be scored and is rejected.
    partial = sorted(c["claim_id"] for c in gt["claims"]
                     if fset & {x["file_name"] for x in c["files"]} and not {x["file_name"] for x in c["files"]} <= fset)
    if partial:
        sys.exit(f"{TITLE}: the run holds only some documents of claims {partial}; select whole claims (or 'all')")
    claims = [c for c in gt["claims"] if {x["file_name"] for x in c["files"]} <= fset]
    idx = defaultdict(list)
    for c in claims:
        idx[(n_id(c["customer_number"]), c["target_month"])].append(c)

    def find(rec):
        cn, tm = rec.get("customer_number"), rec.get("target_month")   # schema-invalid types never match a claim
        cs = idx.get((n_id(cn), tm), []) if isinstance(cn, str) and isinstance(tm, str) else []
        if len(cs) > 1:
            cs = [c for c in cs if n_id(c["contract_number"]) == n_id(rec.get("contract_number"))] or cs
        if len(cs) > 1:
            cs = [c for c in cs if c["amount"] is not None and c["amount"] == rec.get("billed_amount")] or cs
        return cs[0] if len(cs) == 1 else None

    book = defaultdict(list)          # claim_id -> [(file, amount)]
    unknown = []
    for f in files:
        if status[f] != "success":
            continue
        for r in lst(dct(preds.get(f)).get("records")):
            if not isinstance(r, dict):
                continue
            c = find(r)
            amt = num(r.get("billed_amount")) or 0
            if c is None:
                unknown.append({"file": f, "doc_key": truth[f]["doc_key"], "site_name": r.get("site_name"),
                                "target_month": r.get("target_month"), "amount": amt})
            else:
                book[c["claim_id"]].append((f, amt))
    led = Counter()
    rows = []
    for c in claims:
        b = book.get(c["claim_id"], [])
        cfiles = [x["file_name"] for x in c["files"]]
        flagged = [f for f in cfiles if status[f] == "needs_review"]
        booked = sum(a for _, a in b)
        if c["action"] == "book":
            X = c["amount"]
            led["truth_yen"] += X
            if not b:
                outc = "held" if flagged else "dropped"
                led["deferred_yen" if flagged else "under_yen"] += X
            elif len(b) > 1:
                outc = "double"
            elif booked != X:
                outc = "wrong_amount"
            else:
                outc = "correct"
            if b:
                led["over_yen"] += max(0, booked - X)
                led["under_yen"] += max(0, X - booked)
        else:
            outc = "auto_booked" if b else ("held" if flagged else "dropped")
            led["hold_auto_booked_yen"] += booked
        led["booked_yen"] += booked
        ok = outc == "correct" if c["action"] == "book" else outc == "held"
        rows.append({"claim_id": c["claim_id"], "group": c["group"], "site_name": c["site_name"], "target_month": c["target_month"],
                     "contract_number": c["contract_number"], "action": c["action"], "amount": c["amount"], "outcome": outc,
                     "ok": ok, "bookings": [{"doc_key": truth[f]["doc_key"], "amount": a} for f, a in b],
                     "flagged_docs": [truth[f]["doc_key"] for f in flagged],
                     "all_files_flagged": len(flagged) == len(cfiles)})
    led["unknown_yen"] = sum(u["amount"] for u in unknown)
    led["booked_yen"] += led["unknown_yen"]
    oc = Counter((r["action"], r["outcome"]) for r in rows)
    nb = sum(r["action"] == "book" for r in rows)
    nh = len(rows) - nb
    out["claims"] = {
        "evaluated": len(rows), "book": nb, "hold": nh,
        "correct": sum(r["ok"] for r in rows),
        "book_correct": oc["book", "correct"], "book_double": oc["book", "double"], "book_wrong_amount": oc["book", "wrong_amount"],
        "book_held": oc["book", "held"], "book_dropped": oc["book", "dropped"],
        "hold_held": oc["hold", "held"], "hold_auto_booked": oc["hold", "auto_booked"], "hold_dropped": oc["hold", "dropped"],
        "hold_all_files_flagged": sum(r["all_files_flagged"] for r in rows if r["action"] == "hold"),
        "unknown_bookings": len(unknown),
    }
    out["ledger"] = {
        "truth_yen": led["truth_yen"], "booked_yen": led["booked_yen"],
        "over_booked_yen": led["over_yen"] + led["unknown_yen"], "under_booked_yen": led["under_yen"],
        "deferred_yen": led["deferred_yen"], "hold_auto_booked_yen": led["hold_auto_booked_yen"],
        "unknown_booked_yen": led["unknown_yen"],
        "exact": led["over_yen"] + led["unknown_yen"] == 0 and led["under_yen"] == 0 and led["deferred_yen"] == 0
        and led["hold_auto_booked_yen"] == 0,
    }

    # ---------------------------------------------------------------- groups
    gfiles = defaultdict(set)
    for f in files:
        gfiles[(truth[f].get("relation") or {}).get("group") or "K"].add(f)
    gok = defaultdict(lambda: True)
    for r in rows:
        gok[r["group"] or "K"] &= r["ok"]
    for u in unknown:
        gok[(truth[u["file"]].get("relation") or {}).get("group") or "K"] = False
    out["groups"] = {g: gok[g] for g in sorted(gfiles)}
    out["groups_correct"] = sum(v for g, v in out["groups"].items() if g != "K")
    out["groups_total"] = sum(1 for g in out["groups"] if g != "K")

    # ---------------------------------------------------------------- relation notes and workload
    rel = Counter()
    for f in files:
        p = dct(preds.get(f))
        reasons = [r for r in lst(p.get("review_reasons")) if isinstance(r, dict)]
        cross = [r for r in reasons if isinstance(r.get("code"), str) and r["code"] in CROSS]
        if not cross:
            continue
        rel["docs"] += 1
        partners = gfiles[(truth[f].get("relation") or {}).get("group") or "K"] - {f}
        named = {Path(x).name for r in cross for x in lst(r.get("related_files")) if isinstance(x, str)}
        rel["names_partner"] += bool(named & partners)
        rel["unknown_names"] += len(named - fset)
    st = Counter(status[f] for f in files)
    ref = sum(status[f] == truth[f]["reference"]["status"] for f in files)
    out["documents"] = {"status_counts": {k or "missing": v for k, v in st.items()},
                        "cross_reason_docs": rel["docs"], "cross_reason_names_group_partner": rel["names_partner"],
                        "related_files_not_in_input": rel["unknown_names"],
                        "reference_status_agreement": ref,
                        "reference_status_mismatches": [f"{truth[f]['doc_key']}: ref {truth[f]['reference']['status']} / pred {status[f]}"
                                                        for f in files if status[f] != truth[f]["reference"]["status"]]}

    # ---------------------------------------------------------------- reading accuracy (records vs printed records)
    R = Counter()
    rerr = []
    for f in files:
        p = preds.get(f)
        if not isinstance(p, dict):
            continue
        t = truth[f]
        e = t["expected"]
        if p.get("issuer") is not None or p.get("status") != "out_of_scope":
            R["issuer_slots"] += 1
            R["issuer_ok"] += eq("issuer", p.get("issuer"), e["issuer"])
            R["doctype_ok"] += p.get("document_type") == e["document_type"]
        precs = [r for r in lst(p.get("records")) if isinstance(r, dict)]
        trecs = t["printed_records"]
        m = E.match_records(precs, trecs)
        R["pred_records"] += len(precs)
        R["unmatched_pred_records"] += len(precs) - len(m)
        for j, i in m.items():
            pr, tr = precs[i], trecs[j]
            for fld in E.FIELDS:
                tv, pv = tr[fld], pr.get(fld)
                ok = eq(fld, pv, tv)
                R["slots"] += 1; R["correct"] += ok
                R["truth_null"] += tv is None
                R["hallucinated"] += tv is None and pv is not None
                if not ok:
                    rerr.append(f"{t['doc_key']} rec{j}.{fld}: pred={pv!r} truth={tv!r}")
                if ok and tv is not None:
                    pe = dct(dct(pr.get("evidence")).get(fld))
                    R["ev_checked"] += 1
                    R["ev_page"] += isinstance(pe.get("page"), int) and pe["page"] in {x["page"] for x in tr["evidence"].get(fld, [])}
                    R["ev_text"] += any(n_ev(x["text"]) in n_ev(pe.get("text", "")) for x in tr["evidence"].get(fld, [])) or \
                        (fld == "target_month" and "derived" in tr and bool(pe.get("text")))
            if tr["line_items"]:
                hit, n, extra = E.item_match(lst(pr.get("line_items")), tr["line_items"])
                R["items_truth"] += n; R["items_hit"] += hit; R["items_extra"] += extra

    def rate(a, b):
        return a / b if b else None
    out["reading"] = {"field_accuracy": rate(R["correct"], R["slots"]), "field_slots": R["slots"],
                      "hallucinated": R["hallucinated"], "truth_null_slots": R["truth_null"],
                      "evidence_page_accuracy": rate(R["ev_page"], R["ev_checked"]),
                      "evidence_text_contains_value_rate": rate(R["ev_text"], R["ev_checked"]),
                      "line_items_matched": f"{R['items_hit']}/{R['items_truth']}", "line_items_extra": R["items_extra"],
                      "issuer_accuracy": rate(R["issuer_ok"], R["issuer_slots"]), "document_type_accuracy": rate(R["doctype_ok"], R["issuer_slots"]),
                      "predicted_records": R["pred_records"], "unmatched_predicted_records": R["unmatched_pred_records"],
                      "errors_sample": rerr[:30]}
    out["per_claim"] = rows
    out["unknown_bookings"] = unknown
    (run / "evaluation.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    (run / "evaluation.md").write_text(render(out))
    print(render(out))


def pct(x):
    return "n/a" if x is None else f"{100 * x:.1f}%"


def render(o):
    c, l, d, r = o["claims"], o["ledger"], o["documents"], o["reading"]
    L = [f"# {TITLE} evaluation: {o['run']}", ""]
    if o.get("results_json_error"):
        L += [f"**results.json could not be read**: {o['results_json_error']}", ""]
    L += ["| metric | value |", "|---|---|",
          f"| documents in run / in results.json | {o['files']} / {o['documents_in_results']} |",
          f"| JSON Schema valid | {o.get('schema_file_valid')} ({o.get('schema_error_count')} errors) |",
          f"| **claims correct** | **{c['correct']} / {c['evaluated']}** |",
          f"| book claims: correct / double / wrong amount / held / dropped | {c['book_correct']} / {c['book_double']} / {c['book_wrong_amount']} / "
          f"{c['book_held']} / {c['book_dropped']} (of {c['book']}) |",
          f"| hold claims: held / auto-booked / dropped (all files flagged) | {c['hold_held']} / {c['hold_auto_booked']} / {c['hold_dropped']} "
          f"({c['hold_all_files_flagged']}) (of {c['hold']}) |",
          f"| bookings matching no claim | {c['unknown_bookings']} |",
          f"| **ledger: truth / booked** | **{l['truth_yen']:,} / {l['booked_yen']:,} yen** |",
          f"| over-booked / under-booked (silent) | {l['over_booked_yen']:,} / {l['under_booked_yen']:,} yen |",
          f"| deferred to review (book claims held) / hold claims auto-booked | {l['deferred_yen']:,} / {l['hold_auto_booked_yen']:,} yen |",
          f"| relation groups correct | {o['groups_correct']} / {o['groups_total']} |",
          f"| document status counts | {d['status_counts']} |",
          f"| cross-document reasons naming a partner file | {d['cross_reason_names_group_partner']} / {d['cross_reason_docs']} |",
          f"| agreement with Test 4c's explicit §9 (info) | {d['reference_status_agreement']} / {o['files']} |",
          f"| reading: field accuracy / values where none printed | {pct(r['field_accuracy'])} ({r['field_slots']} slots) / {r['hallucinated']} |",
          f"| reading: evidence page / text / line items (extra) | {pct(r['evidence_page_accuracy'])} / {pct(r['evidence_text_contains_value_rate'])} / "
          f"{r['line_items_matched']} ({r['line_items_extra']}) |",
          f"| reading: issuer / document type / unmatched predicted records | {pct(r['issuer_accuracy'])} / {pct(r['document_type_accuracy'])} / "
          f"{r['unmatched_predicted_records']} |", "",
          "## Claims", "", "| claim | group | site | month | truth | outcome | bookings | flagged |", "|---|---|---|---|---|---|---|---|"]
    for x in o["per_claim"]:
        tr = f"book {x['amount']:,}" if x["action"] == "book" else "hold"
        bk = ", ".join(f"{b['doc_key']} {b['amount']:,}" for b in x["bookings"]) or "-"
        L.append(f"| {x['claim_id']} | {x['group'] or '-'} | {x['site_name']} | {x['target_month']} | {tr} | "
                 f"{'✅' if x['ok'] else '❌'} {x['outcome']} | {bk} | {', '.join(x['flagged_docs']) or '-'} |")
    L += ["", "Groups: " + ", ".join(f"{g} {'✅' if ok else '❌'}" for g, ok in o["groups"].items())]
    if o["unknown_bookings"]:
        L += ["", "Unknown bookings: " + "; ".join(f"{u['doc_key']} {u['site_name']} {u['target_month']} {u['amount']:,}" for u in o["unknown_bookings"])]
    if d["reference_status_mismatches"]:
        L += ["", "Status differs from Test 4c's explicit §9 (info): " + "; ".join(d["reference_status_mismatches"])]
    if r["errors_sample"]:
        L += ["", "Reading errors (sample): " + "; ".join(r["errors_sample"])]
    if o.get("schema_errors_sample"):
        L += ["", "## Schema errors (sample)", ""] + [f"- `{e}`" for e in o["schema_errors_sample"]]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
