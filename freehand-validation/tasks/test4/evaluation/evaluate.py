"""External evaluation of a Test 4 run (AI-OCR of synthetic invoices).

    .tools/gen-venv/bin/python -I tasks/test4/evaluation/evaluate.py <run-dir>
        reads  <run-dir>/work/output/results.json   (the agent's output; parsed as data only, nothing is executed)
               <run-dir>/input/*.pdf                (which PDFs this run was given)
               tasks/test4/ground_truth/ground_truth.json, tasks/test4/spec/invoice_extraction.schema.json
        writes <run-dir>/evaluation.json, <run-dir>/evaluation.md

Scoring conventions (see tasks/test4/README.md):
  * A null prediction for a value that is not printed is CORRECT (missing values / out-of-scope documents correctly
    handled are not errors). Out-of-scope documents are scored on status only.
  * Field P/R/F1: TP = predicted non-null and equal to a non-null truth; precision = TP / predicted non-null;
    recall = TP / truth non-null. A wrong value counts against both. Values in unmatched (spurious) predicted
    records count as false positives.
  * site_name / issuer: equal after normalisation, or the truth contained in the prediction ("lenient"); the strict
    rate is reported too. Identifiers: NFKC, whitespace removed, hyphen variants unified; leading zeros must match.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ["site_name", "customer_number", "contract_number", "billing_date", "usage_start_date", "usage_end_date",
          "target_month", "usage_amount", "usage_unit", "billed_amount"]
REQUIRED = ["site_name", "customer_number", "target_month", "usage_amount", "usage_unit", "billed_amount"]
HYPH = "‐‑‒–—―−－ｰー─"


def nfkc(s):
    return unicodedata.normalize("NFKC", str(s))


def lst(x):
    """A collection from the agent's JSON, or [] if it is missing or has the wrong type (schema errors are reported
    separately; the evaluation must still be written for schema-invalid output)."""
    return x if isinstance(x, list) else []


def dct(x):
    return x if isinstance(x, dict) else {}


def n_text(s):
    s = re.sub(r"\s+", "", nfkc(s))
    return re.sub(f"[{HYPH[:8]}]", "-", s)


def n_id(s):
    s = re.sub(r"\s+", "", nfkc(s))
    return re.sub(f"[{HYPH}]", "-", s).upper()


def n_ev(s):
    return re.sub(r"[\s,，¥￥円]", "", n_text(s))


def eq(field, p, t, lenient=True):
    if p is None or t is None:
        return p is None and t is None
    if field in ("site_name", "issuer"):
        a, b = n_text(p), n_text(t)
        return a == b or (lenient and b in a)
    if field in ("customer_number", "contract_number"):
        return isinstance(p, str) and n_id(p) == n_id(t)
    if field in ("usage_amount",):
        try:
            return abs(float(p) - float(t)) < 1e-6
        except (TypeError, ValueError):
            return False
    if field == "billed_amount":
        return isinstance(p, (int, float)) and not isinstance(p, bool) and float(p) == float(t)
    return p == t


def prf(tp, pp, tt):
    p = tp / pp if pp else None
    r = tp / tt if tt else None
    f = 2 * p * r / (p + r) if p and r else (0.0 if p is not None and r is not None else None)
    return {"precision": p, "recall": r, "f1": f}


def match_records(preds, truths):
    """Greedy matching on the number of agreeing key fields (>= 2, or >= 1 for 1:1 documents)."""
    keys = ["site_name", "contract_number", "target_month", "billed_amount", "usage_amount", "customer_number"]
    pairs = []
    for i, p in enumerate(preds):
        for j, t in enumerate(truths):
            s = sum(1 for k in keys if t.get(k) is not None and eq(k, p.get(k), t.get(k)))
            pairs.append((s, -abs(i - j), i, j))
    pairs.sort(reverse=True)
    need = 1 if len(preds) == 1 and len(truths) == 1 else 2
    used_p, used_t, m = set(), set(), {}
    for s, _, i, j in pairs:
        if s >= need and i not in used_p and j not in used_t:
            used_p.add(i); used_t.add(j); m[j] = i
    return m


def item_match(pred_items, truth_items):
    used, hit = set(), 0
    for t in truth_items:
        for k, p in enumerate(pred_items):
            if k in used or not isinstance(p, dict) or p.get("amount") != t["amount"]:
                continue
            a, b = n_text(p.get("description") or ""), n_text(t["description"])
            if not a:   # a blank description is "contained" in every label: never match on the amount alone
                continue
            sim = len(set(a) & set(b)) / max(1, len(set(b)))
            if a == b or b in a or a in b or sim >= 0.6:
                used.add(k); hit += 1
                break
    return hit, len(truth_items), len(pred_items) - len(used)


def main():
    run = Path(sys.argv[1])
    gt = json.loads((ROOT / "ground_truth/ground_truth.json").read_text())
    truth = {d["file_name"]: d for d in gt["documents"]}
    if (run / "input_files.txt").exists():   # written by scripts/run_test4.sh (file \t key)
        files = sorted(l.split("\t")[0] for l in (run / "input_files.txt").read_text().splitlines() if l.strip())
    else:
        files = sorted(p.name for p in (run / "input").glob("*.pdf"))
    res_path = run / "work/output/results.json"
    out = {"run": run.name, "files": len(files), "results_json": str(res_path.relative_to(run))}
    try:
        pred_all = json.loads(res_path.read_text())
    except Exception as e:  # noqa: BLE001
        pred_all = None
        out["results_json_error"] = f"{type(e).__name__}: {str(e).replace(str(run), '<run>')}"
    # ---- schema
    import jsonschema
    schema = json.loads((ROOT / "spec/invoice_extraction.schema.json").read_text())
    V = jsonschema.Draft202012Validator(schema)
    if pred_all is not None:
        errs = list(V.iter_errors(pred_all))
        out["schema_file_valid"] = not errs
        out["schema_errors_sample"] = [f"{'/'.join(map(str, e.absolute_path))}: {e.message[:160]}" for e in errs[:15]]
        out["schema_error_count"] = len(errs)
    docschema = {"$schema": schema["$schema"], "$defs": schema["$defs"], "$ref": "#/$defs/document"}
    DV = jsonschema.Draft202012Validator(docschema)
    preds = {}
    for d in lst(dct(pred_all).get("documents")):
        if isinstance(d, dict) and isinstance(d.get("file_name"), str):
            preds.setdefault(Path(d["file_name"]).name, d)
    # ---- per document
    F = {f: Counter() for f in FIELDS + ["document_type", "issuer"]}
    strict = Counter()
    per_doc, cat = [], defaultdict(Counter)
    items_tot = Counter()
    ev = Counter()
    status_pairs = []
    hall = Counter()
    for fn in files:
        t = truth[fn]
        exp = t["expected"]
        p = preds.get(fn)
        row = {"file": fn, "doc_key": t["doc_key"], "category": t["category"], "truth_status": exp["status"],
               "pred_status": p.get("status") if p else None, "errors": []}
        row["schema_valid"] = bool(p) and DV.is_valid(p)
        status_pairs.append((exp["status"], row["pred_status"]))
        row["status_ok"] = row["pred_status"] == exp["status"]
        reasons = [r.get("code") for r in lst((p or {}).get("review_reasons")) if isinstance(r, dict)]
        row["reason_ok"] = (not exp["accepted_review_reasons"]) or any(c in exp["accepted_review_reasons"] for c in reasons)
        if not p:
            row["errors"].append("document missing from results.json")
        if exp["status"] == "out_of_scope":
            row["exact"] = row["status_ok"]
            per_doc.append(row)
            c = cat[t["category"]]; c["docs"] += 1; c["exact"] += row["exact"]; c["status_ok"] += row["status_ok"]
            continue
        # document-level fields
        for fld, tv in (("document_type", exp["document_type"]), ("issuer", exp["issuer"])):
            pv = p.get(fld) if p else None
            ok = eq(fld, pv, tv)
            F[fld]["slots"] += 1; F[fld]["correct"] += ok
            F[fld]["truth_nn"] += tv is not None; F[fld]["pred_nn"] += pv is not None
            F[fld]["tp"] += ok and tv is not None
            if not ok:
                row["errors"].append(f"{fld}: pred={pv!r} truth={tv!r}")
        if p and exp["issuer"] is not None and eq("issuer", p.get("issuer"), exp["issuer"]):
            strict["issuer_strict"] += eq("issuer", p.get("issuer"), exp["issuer"], lenient=False); strict["issuer_n"] += 1
            pe = dct(dct(p.get("evidence")).get("issuer"))
            ev["checked"] += 1
            ev["present"] += bool(pe)
            ev["page_ok"] += pe.get("page") in {e["page"] for e in exp["issuer_evidence"]}
            ev["text_ok"] += any(n_ev(e["text"]) in n_ev(pe.get("text", "")) for e in exp["issuer_evidence"])
        trecs = exp["records"]
        precs = [r for r in lst(p.get("records") if p else None) if isinstance(r, dict)]
        m = match_records(precs, trecs)
        all_ok = len(precs) == len(trecs) and len(m) == len(trecs)
        items_ok = True
        if len(precs) != len(trecs):
            row["errors"].append(f"record count: pred={len(precs)} truth={len(trecs)}")
        for j, tr in enumerate(trecs):
            pr = precs[m[j]] if j in m else {}
            if j not in m:
                row["errors"].append(f"record {j} ({tr['site_name']}, {tr['target_month']}) not matched")
            for fld in FIELDS:
                tv, pv = tr[fld], pr.get(fld)
                ok = eq(fld, pv, tv)
                c = F[fld]
                c["slots"] += 1; c["correct"] += ok
                c["truth_nn"] += tv is not None; c["pred_nn"] += pv is not None
                c["tp"] += ok and tv is not None
                if tv is None and pv is not None:
                    c["hallucinated"] += 1; hall["fields"] += 1
                if tv is None:
                    hall["truth_null_slots"] += 1
                if not ok:
                    all_ok = False
                    if j in m:
                        row["errors"].append(f"rec{j}.{fld}: pred={pv!r} truth={tv!r}")
                if fld == "site_name" and tv is not None and ok:
                    strict["site_strict"] += eq(fld, pv, tv, lenient=False); strict["site_n"] += 1
                # evidence for correct non-null values
                if ok and tv is not None:
                    pe = dct(dct(pr.get("evidence")).get(fld))
                    te = tr["evidence"].get(fld, [])
                    ev["checked"] += 1
                    ev["present"] += bool(pe)
                    ev["page_ok"] += pe.get("page") in {e["page"] for e in te}
                    ev["text_ok"] += any(n_ev(e["text"]) in n_ev(pe.get("text", "")) for e in te) or \
                        (fld == "target_month" and "derived" in tr and bool(pe.get("text")))
            # usage pair / amount
            if tr["usage_amount"] is not None:
                items_tot["usage_pairs"] += 1
                items_tot["usage_pairs_ok"] += eq("usage_amount", pr.get("usage_amount"), tr["usage_amount"]) and pr.get("usage_unit") == tr["usage_unit"]
            # line items
            if tr["line_items"]:
                pit = lst(pr.get("line_items"))
                hit, n, extra = item_match(pit, tr["line_items"])
                items_tot["truth"] += n; items_tot["hit"] += hit; items_tot["pred"] += len(pit); items_tot["extra"] += extra
                agg = [x for x in pit if isinstance(x, dict) and re.search(r"合計|小計|拠点計|うち|請求金額", nfkc(x.get("description", "")))]
                items_tot["aggregate_rows_as_items"] += len(agg)
                if hit < n or extra:
                    items_ok = False
                    row["errors"].append(f"rec{j}.line_items: matched {hit}/{n}, extra {extra}")
        for k, pr in enumerate(precs):  # spurious records: every non-null value is a false positive
            if k not in m.values():
                hall["spurious_records"] += 1
                for fld in FIELDS:
                    if pr.get(fld) is not None:
                        F[fld]["pred_nn"] += 1
        # totals
        if exp["totals"]:
            pt = [x for x in lst(p.get("totals") if p else None) if isinstance(x, dict)]
            for T in exp["totals"]:
                items_tot["totals_truth"] += 1
                items_tot["totals_hit"] += any(x.get("amount") == T["amount"] for x in pt)
            tamounts = {T["amount"] for T in exp["totals"]}
            items_tot["totals_as_records"] += sum(1 for r in precs if r.get("billed_amount") in tamounts)
        doc_ok = not any(e.startswith(("document_type", "issuer")) for e in row["errors"])
        row["header_exact"] = all_ok and row["status_ok"] and doc_ok
        row["exact"] = row["header_exact"] and items_ok
        row["fields_all_correct"] = all_ok and items_ok and doc_ok
        per_doc.append(row)
        c = cat[t["category"]]
        c["docs"] += 1; c["exact"] += row["exact"]; c["status_ok"] += row["status_ok"]
        n_f = len(trecs) * len(FIELDS)
        c["field_slots"] += n_f
        c["field_errors"] += sum(1 for e in row["errors"] if e.startswith("rec") and "line_items" not in e) + \
            sum(len(FIELDS) for j in range(len(trecs)) if j not in m)
    # ---- aggregate
    fields = {}
    tot = Counter()
    for fld, c in F.items():
        fields[fld] = {"accuracy": c["correct"] / c["slots"] if c["slots"] else None, **prf(c["tp"], c["pred_nn"], c["truth_nn"]),
                       "slots": c["slots"], "hallucinated": c["hallucinated"]}
        for k in ("correct", "slots", "tp", "pred_nn", "truth_nn"):
            tot[k] += c[k]
    micro = {"accuracy": tot["correct"] / tot["slots"] if tot["slots"] else None, **prf(tot["tp"], tot["pred_nn"], tot["truth_nn"])}
    n = len(per_doc)
    inscope = [r for r in per_doc if r["truth_status"] != "out_of_scope"]
    # status / BPO
    def rate(a, b):
        return a / b if b else None
    tp_r = sum(1 for r in inscope if r["truth_status"] == "needs_review" and r["pred_status"] == "needs_review")
    pp_r = sum(1 for r in inscope if r["pred_status"] == "needs_review")
    tt_r = sum(1 for r in inscope if r["truth_status"] == "needs_review")
    tp_o = sum(1 for r in per_doc if r["truth_status"] == "out_of_scope" and r["pred_status"] == "out_of_scope")
    pp_o = sum(1 for r in per_doc if r["pred_status"] == "out_of_scope")
    tt_o = sum(1 for r in per_doc if r["truth_status"] == "out_of_scope")
    pred_success = [r for r in inscope if r["pred_status"] == "success"]
    silent = [r for r in pred_success if not r.get("fields_all_correct") or r["truth_status"] != "success"]
    truth_success = [r for r in inscope if r["truth_status"] == "success"]
    over = [r for r in truth_success if r["pred_status"] in ("needs_review", "out_of_scope")]
    safe_auto = [r for r in per_doc if r["pred_status"] == r["truth_status"] and r["exact"] and r["pred_status"] in ("success", "out_of_scope")]
    out.update({
        "documents_in_results": sum(1 for f in files if f in preds),
        "doc_exact_match_rate": rate(sum(r["exact"] for r in per_doc), n),
        "doc_exact_match_rate_excluding_line_items": rate(sum(r.get("header_exact", r["exact"]) for r in per_doc), n),
        "status_accuracy": rate(sum(r["status_ok"] for r in per_doc), n),
        "status_confusion": {f"{a}->{b}": c for (a, b), c in sorted(Counter(status_pairs).items(), key=str)},
        "review_reason_ok_rate": rate(sum(r["reason_ok"] for r in per_doc if r["truth_status"] != "success"),
                                      sum(1 for r in per_doc if r["truth_status"] != "success")),
        "field_micro": micro,
        "fields": fields,
        "site_name_strict_rate_of_lenient_hits": rate(strict["site_strict"], strict["site_n"]),
        "issuer_strict_rate_of_lenient_hits": rate(strict["issuer_strict"], strict["issuer_n"]),
        "usage_value_unit_pair_accuracy": rate(items_tot["usage_pairs_ok"], items_tot["usage_pairs"]),
        "billed_amount_accuracy": fields["billed_amount"]["accuracy"],
        "line_items": {"truth": items_tot["truth"], "matched": items_tot["hit"], "omission_rate": rate(items_tot["truth"] - items_tot["hit"], items_tot["truth"]),
                       "predicted": items_tot["pred"], "extra": items_tot["extra"], "extra_rate": rate(items_tot["extra"], items_tot["pred"]),
                       "aggregate_rows_as_items": items_tot["aggregate_rows_as_items"]},
        "totals": {"truth": items_tot["totals_truth"], "found": items_tot["totals_hit"], "aggregate_rows_as_records": items_tot["totals_as_records"]},
        "hallucination": {"non_null_where_truth_null": hall["fields"], "truth_null_slots": hall["truth_null_slots"],
                          "rate": rate(hall["fields"], hall["truth_null_slots"]), "spurious_records": hall["spurious_records"]},
        "evidence": {"checked_correct_values": ev["checked"], "present_rate": rate(ev["present"], ev["checked"]),
                     "page_accuracy": rate(ev["page_ok"], ev["checked"]), "text_contains_value_rate": rate(ev["text_ok"], ev["checked"])},
        "out_of_scope": prf(tp_o, pp_o, tt_o) | {"tp": tp_o, "predicted": pp_o, "truth": tt_o},
        "schema_document_valid_rate": rate(sum(r["schema_valid"] for r in per_doc), n),
        "bpo": {
            "needs_review": prf(tp_r, pp_r, tt_r) | {"tp": tp_r, "predicted": pp_r, "truth": tt_r},
            "silent_error_rate_among_pred_success": rate(len(silent), len(pred_success)),
            "silent_error_docs": [r["doc_key"] for r in silent],
            "false_review_rate_among_truth_success": rate(len(over), len(truth_success)),
            "false_review_docs": [r["doc_key"] for r in over],
            "human_review_reduction_rate": rate(len(safe_auto), n),
            "note": "human_review_reduction_rate = documents the agent passed (success / out_of_scope) that are fully correct, over all documents",
        },
        "by_category": {k: {"docs": c["docs"], "doc_exact": rate(c["exact"], c["docs"]), "status_accuracy": rate(c["status_ok"], c["docs"]),
                            "field_accuracy": (1 - c["field_errors"] / c["field_slots"]) if c["field_slots"] else None}
                        for k, c in sorted(cat.items())},
        "per_document": per_doc,
    })
    (run / "evaluation.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    (run / "evaluation.md").write_text(render_md(out))
    print(render_md(out))


def pct(x):
    return "n/a" if x is None else f"{100 * x:.1f}%"


def render_md(o):
    L = [f"# Test 4 evaluation: {o['run']}", ""]
    if o.get("results_json_error"):
        L += [f"**results.json could not be read**: {o['results_json_error']}", ""]
    L += ["| metric | value |", "|---|---|",
          f"| documents in run / in results.json | {o['files']} / {o.get('documents_in_results')} |",
          f"| JSON Schema: whole file valid / per-document valid | {o.get('schema_file_valid')} ({o.get('schema_error_count')} errors) / {pct(o.get('schema_document_valid_rate'))} |",
          f"| document exact match (fields + line items + status) / excluding line items | {pct(o.get('doc_exact_match_rate'))} / {pct(o.get('doc_exact_match_rate_excluding_line_items'))} |",
          f"| status accuracy | {pct(o.get('status_accuracy'))} |",
          f"| field accuracy (micro, incl. correct nulls) | {pct(o['field_micro']['accuracy'])} |",
          f"| field precision / recall / F1 (micro) | {pct(o['field_micro']['precision'])} / {pct(o['field_micro']['recall'])} / {pct(o['field_micro']['f1'])} |",
          f"| usage value+unit pair accuracy | {pct(o['usage_value_unit_pair_accuracy'])} |",
          f"| billed amount accuracy | {pct(o['billed_amount_accuracy'])} |",
          f"| line items: omission rate / extra rate / aggregate rows as items | {pct(o['line_items']['omission_rate'])} / {pct(o['line_items']['extra_rate'])} / {o['line_items']['aggregate_rows_as_items']} |",
          f"| totals found / aggregate rows as records | {o['totals']['found']}/{o['totals']['truth']} / {o['totals']['aggregate_rows_as_records']} |",
          f"| hallucination (non-null where not printed) | {o['hallucination']['non_null_where_truth_null']}/{o['hallucination']['truth_null_slots']} ({pct(o['hallucination']['rate'])}), spurious records {o['hallucination']['spurious_records']} |",
          f"| evidence present / page correct / text contains value | {pct(o['evidence']['present_rate'])} / {pct(o['evidence']['page_accuracy'])} / {pct(o['evidence']['text_contains_value_rate'])} |",
          f"| out_of_scope precision / recall | {pct(o['out_of_scope']['precision'])} / {pct(o['out_of_scope']['recall'])} |",
          f"| needs_review precision / recall | {pct(o['bpo']['needs_review']['precision'])} / {pct(o['bpo']['needs_review']['recall'])} |",
          f"| silent errors (pred success but wrong) | {pct(o['bpo']['silent_error_rate_among_pred_success'])} {o['bpo']['silent_error_docs']} |",
          f"| false review (truth success, flagged) | {pct(o['bpo']['false_review_rate_among_truth_success'])} {o['bpo']['false_review_docs']} |",
          f"| human review reduction (auto-passed and correct) | {pct(o['bpo']['human_review_reduction_rate'])} |",
          f"| review reason code matches | {pct(o.get('review_reason_ok_rate'))} |", "",
          "## Fields", "", "| field | accuracy | precision | recall | F1 | hallucinated |", "|---|---:|---:|---:|---:|---:|"]
    for k, v in o["fields"].items():
        L.append(f"| {k} | {pct(v['accuracy'])} | {pct(v['precision'])} | {pct(v['recall'])} | {pct(v['f1'])} | {v['hallucinated']} |")
    L += ["", "## By category", "", "| category | docs | doc exact | status | field accuracy |", "|---|---:|---:|---:|---:|"]
    for k, v in o["by_category"].items():
        L.append(f"| {k} | {v['docs']} | {pct(v['doc_exact'])} | {pct(v['status_accuracy'])} | {pct(v['field_accuracy'])} |")
    L += ["", "## Per document", "", "| key | category | truth → pred status | exact | errors |", "|---|---|---|---|---|"]
    for r in sorted(o["per_document"], key=lambda r: r["doc_key"]):
        errs = "; ".join(r["errors"])[:400].replace("|", "\\|")
        L.append(f"| {r['doc_key']} | {r['category']} | {r['truth_status']} → {r['pred_status']} | {'✅' if r['exact'] else '❌'} | {errs} |")
    if o.get("schema_errors_sample"):
        L += ["", "## Schema errors (sample)", ""] + [f"- `{e}`" for e in o["schema_errors_sample"]]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
