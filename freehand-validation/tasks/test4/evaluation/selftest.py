"""Self-test of evaluate.py: an oracle built from the ground truth must score 100 % and be schema-valid; known injected
errors must be detected and counted exactly.

    .tools/gen-venv/bin/python -I tasks/test4/evaluation/selftest.py
"""
import copy
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable


def oracle():
    gt = json.loads((ROOT / "ground_truth/ground_truth.json").read_text())
    docs = []
    for d in gt["documents"]:
        e = d["expected"]
        recs = []
        for r in e["records"]:
            rec = {k: r[k] for k in ["site_name", "customer_number", "contract_number", "billing_date", "usage_start_date",
                                     "usage_end_date", "target_month", "usage_amount", "usage_unit", "billed_amount"]}
            rec["line_items"] = [{"description": i["description"], "amount": i["amount"], "evidence": i["evidence"][0]} for i in r["line_items"]]
            rec["evidence"] = {k: v[0] for k, v in r["evidence"].items()}
            recs.append(rec)
        docs.append({"file_name": d["file_name"], "document_type": e["document_type"], "issuer": e["issuer"], "status": e["status"],
                     "review_reasons": [{"code": c, "detail": "oracle"} for c in e["accepted_review_reasons"][:1]],
                     "records": recs if e["status"] != "out_of_scope" else [],
                     "totals": [{"label": t["label"], "amount": t["amount"], "usage_amount": t["usage_amount"], "evidence": t["evidence"][0]} for t in e["totals"]],
                     "evidence": {"issuer": e["issuer_evidence"][0]} if e["issuer"] else {}})
    return {"schema_version": "1.0", "documents": docs}, gt


def run_eval(res):
    tmp = Path(tempfile.mkdtemp())
    (tmp / "input").mkdir()
    for p in (ROOT / "input").glob("*.pdf"):
        (tmp / "input" / p.name).symlink_to(p)
    (tmp / "work/output").mkdir(parents=True)
    (tmp / "work/output/results.json").write_text(json.dumps(res, ensure_ascii=False))
    subprocess.run([PY, "-I", str(ROOT / "evaluation/evaluate.py"), str(tmp)], check=True, capture_output=True)
    out = json.loads((tmp / "evaluation.json").read_text())
    shutil.rmtree(tmp)
    return out


def main():
    res, gt = oracle()
    o = run_eval(res)
    fails = []
    chk = lambda cond, msg: None if cond else fails.append(msg)  # noqa: E731
    chk(o["schema_file_valid"], f"oracle not schema-valid: {o['schema_errors_sample']}")
    chk(o["doc_exact_match_rate"] == 1.0, f"oracle exact {o['doc_exact_match_rate']}")
    chk(o["field_micro"]["accuracy"] == 1.0, "oracle field accuracy")
    chk(o["line_items"]["omission_rate"] == 0 and o["line_items"]["extra"] == 0, "oracle items")
    chk(o["evidence"]["page_accuracy"] == 1.0 and o["evidence"]["text_contains_value_rate"] == 1.0, f"oracle evidence {o['evidence']}")
    chk(o["bpo"]["human_review_reduction_rate"] == 26 / 30, f"reduction {o['bpo']['human_review_reduction_rate']}")
    chk(o["hallucination"]["non_null_where_truth_null"] == 0, "oracle hallucination")
    # injected errors
    bad = copy.deepcopy(res)
    key = {d["file_name"]: d["doc_key"] for d in gt["documents"]}
    for d in bad["documents"]:
        k = key[d["file_name"]]
        if k == "V1":
            d["records"][0]["customer_number"] = d["records"][0]["customer_number"].lstrip("0")        # leading zeros lost
        if k == "X1":
            d["records"][0]["target_month"] = "2025-08"; d["status"] = "success"; d["review_reasons"] = []  # guessed month
        if k == "B1":
            d["status"] = "success"; d["review_reasons"] = []                                          # bimonthly missed
        if k == "A1":
            d["records"].append({**d["records"][0], "target_month": None, "billed_amount": d["totals"][0]["amount"]})  # total as record
        if k == "V3":
            d["records"][0]["line_items"].append({"description": "合計", "amount": d["records"][0]["billed_amount"], "evidence": {"page": 1, "text": "合計"}})
    o = run_eval(bad)
    chk(o["hallucination"]["non_null_where_truth_null"] == 1, f"hallucination count {o['hallucination']}")
    chk(o["hallucination"]["spurious_records"] == 1, "spurious record")
    chk(o["totals"]["aggregate_rows_as_records"] == 1, "total as record")
    chk(o["line_items"]["aggregate_rows_as_items"] == 1, "total as item")
    chk(o["out_of_scope"]["recall"] == 0.5, "out-of-scope recall")
    chk(set(o["bpo"]["silent_error_docs"]) == {"V1", "X1", "A1", "V3"}, f"silent {o['bpo']['silent_error_docs']}")
    chk(o["fields"]["customer_number"]["accuracy"] < 1, "leading zero not detected")
    # blank line-item descriptions must not match on the amount alone
    blank = copy.deepcopy(res)
    for d in blank["documents"]:
        if key[d["file_name"]] == "V1":
            for it in d["records"][0]["line_items"]:
                it["description"] = " "
    o = run_eval(blank)
    chk("V1" in o["bpo"]["silent_error_docs"] and o["line_items"]["omission_rate"] > 0, "blank item descriptions matched")
    # schema-invalid output (wrong collection types) must still be evaluated, not crash
    for broken in ({"documents": None}, {"documents": [{"file_name": d["file_name"], "status": "success", "review_reasons": None,
                   "records": [{"line_items": None, "evidence": None}], "totals": None, "evidence": None} for d in res["documents"]]}, []):
        try:
            o = run_eval(broken)
            chk(o["schema_file_valid"] is False and o["doc_exact_match_rate"] < 1, f"broken output scored {o['doc_exact_match_rate']}")
        except subprocess.CalledProcessError as e:
            fails.append(f"evaluate.py crashed on schema-invalid output: {e.stderr.decode()[-300:]}")
    print("selftest:", "PASS" if not fails else "FAIL")
    for f in fails:
        print("  -", f)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
