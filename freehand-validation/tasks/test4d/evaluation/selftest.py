"""Self-test of the Test 4d evaluation.

    .tools/gen-venv/bin/python -I tasks/test4d/evaluation/selftest.py

  1. an oracle built from the reference resolution scores every claim correct with an exact ledger and 100 % reading;
  2. another valid handling (keep the scan of G2b instead of the photo, keep the FAX of G5b's correction instead of the
     PDF, put G2d's conflict on one document only) is also fully correct - the score does not depend on Test 4c's
     tie-breaking rules;
  3. injected errors land in exactly the expected claim outcomes and move the ledger by exactly the expected yen.
"""
import copy
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
T4D = HERE.parent
PY = sys.executable
EVAL = HERE / "evaluate.py"
KIND = {"superseded": "not_booked", "duplicate": "not_booked", "covered_by_other_documents": "not_booked",
        "conflicting_documents": "conflict", "cross_document_inconsistency": "conflict"}
# Test 4e reuses this module: its schema has no cross-document codes and no related_files
CODES = {"not_booked": "not_booked_cross_document", "conflict": "cross_document_conflict"}
WITH_RELATED = True


def reason(kind, related):
    r = {"code": CODES[kind], "detail": "t"}
    if WITH_RELATED:
        r["related_files"] = list(related)
    return r
FIELDS = ["site_name", "customer_number", "contract_number", "billing_date", "usage_start_date", "usage_end_date",
          "target_month", "usage_amount", "usage_unit", "billed_amount"]


def rec_out(r):
    o = {k: r[k] for k in FIELDS}
    o["line_items"] = [{"description": i["description"], "amount": i["amount"], "evidence": i["evidence"][0]} for i in r["line_items"]]
    o["evidence"] = {k: v[0] for k, v in r["evidence"].items()}
    return o


def oracle():
    gt = json.loads((T4D / "ground_truth/ground_truth.json").read_text())
    docs = []
    for d in gt["documents"]:
        e, ref = d["expected"], d["reference"]
        keep = ref["kept_record_indices"]
        recs = [rec_out(r) for j, r in enumerate(d["printed_records"]) if keep is None or j in keep]
        docs.append({"file_name": d["file_name"], "document_type": e["document_type"], "issuer": e["issuer"], "status": ref["status"],
                     "review_reasons": [reason(KIND[c], ref["related_files"]) for c in ref["reasons"][:1]],
                     "records": recs if ref["status"] != "out_of_scope" else [],
                     "totals": [{"label": t["label"], "amount": t["amount"], "usage_amount": t["usage_amount"], "evidence": t["evidence"][0]}
                                for t in d["printed_totals"]],
                     "evidence": {"issuer": e["issuer_evidence"][0]} if e["issuer"] else {}})
    return {"schema_version": "1.0", "documents": docs}, gt


def run_eval(res):
    tmp = Path(tempfile.mkdtemp())
    (tmp / "input").mkdir()
    for p in (T4D / "input").glob("*.pdf"):
        (tmp / "input" / p.name).symlink_to(p)
    (tmp / "work/output").mkdir(parents=True)
    (tmp / "work/output/results.json").write_text(json.dumps(res, ensure_ascii=False))
    subprocess.run([PY, "-I", str(EVAL), str(tmp)], check=True, capture_output=True)
    out = json.loads((tmp / "evaluation.json").read_text())
    shutil.rmtree(tmp)
    return out


def main():
    res, gt = oracle()
    by = {d["doc_key"]: d for d in gt["documents"]}
    fails = []
    chk = lambda cond, msg: None if cond else fails.append(msg)  # noqa: E731

    def doc(r, k):
        return next(x for x in r["documents"] if x["file_name"] == by[k]["file_name"])

    def amt(k):
        return by[k]["printed_records"][0]["billed_amount"]

    def as_success(r, k):
        x = doc(r, k)
        x["status"], x["review_reasons"], x["records"] = "success", [], [rec_out(by[k]["printed_records"][0])]

    def as_oos(r, k, partner):
        x = doc(r, k)
        x["status"], x["records"] = "out_of_scope", []
        x["review_reasons"] = [reason("not_booked", [by[partner]["file_name"]])]

    def clean(o, label):
        c, l, rd = o["claims"], o["ledger"], o["reading"]
        chk(o["schema_file_valid"], f"{label}: not schema-valid {o.get('schema_errors_sample')}")
        chk(c["correct"] == c["evaluated"] == len(gt["claims"]), f"{label}: claims {c}")
        chk(l["exact"] and l["booked_yen"] == l["truth_yen"], f"{label}: ledger {l}")
        chk(o["groups_correct"] == o["groups_total"] and all(o["groups"].values()), f"{label}: groups {o['groups']}")
        chk(rd["field_accuracy"] == 1.0 and rd["hallucinated"] == 0 and rd["unmatched_predicted_records"] == 0, f"{label}: reading {rd}")
        chk(rd["evidence_page_accuracy"] == 1.0 and rd["evidence_text_contains_value_rate"] == 1.0, f"{label}: evidence {rd}")

    # 1. oracle
    o = run_eval(res)
    clean(o, "oracle")
    chk(o["documents"]["reference_status_agreement"] == len(gt["documents"]), "oracle reference agreement")
    if WITH_RELATED:
        chk(o["documents"]["cross_reason_names_group_partner"] == o["documents"]["cross_reason_docs"] > 0, f"oracle relation notes {o['documents']}")
    # 2. other valid handling
    alt = copy.deepcopy(res)
    as_success(alt, "G2b-scan"); as_oos(alt, "G2b-photo", "G2b-scan")
    as_success(alt, "G5b-corrfax"); as_oos(alt, "G5b-corr", "G5b-corrfax")
    x = doc(alt, "G2d-b")       # the conflict flagged on G2d-a only; G2d-b put out of scope pointing at it
    x["status"], x["records"] = "out_of_scope", []
    x["review_reasons"] = [reason("not_booked", [by["G2d-a"]["file_name"]])]
    o = run_eval(alt)
    clean(o, "alternative")
    chk(o["claims"]["hold_all_files_flagged"] == o["claims"]["hold"] - 1, f"alternative: all-files-flagged {o['claims']}")
    # 3. injected errors
    bad = copy.deepcopy(res)
    as_success(bad, "G2a-fax")                                     # C04 double
    as_success(bad, "G1a-orig")                                    # C01 double
    as_success(bad, "G5a-corr1"); as_oos(bad, "G5a-corr2", "G5a-corr1")   # C25 wrong amount (the superseded correction)
    as_oos(bad, "G4b-sum", "G4b-ind1")                             # C22 dropped (the row without an individual invoice)
    doc(bad, "G3b-09")["records"][0]["billed_amount"] += amt("G3b-08")    # C12 wrong amount (arrears added)
    as_success(bad, "G4c-ind2")                                    # C24 hold auto-booked
    as_oos(bad, "G5d-10", "G5d-09")                                # C30 dropped (same amount, another month)
    x = doc(bad, "G5c-power")                                      # C28 held without need
    x["status"], x["review_reasons"] = "needs_review", [reason("conflict", [by["G5c-lamp"]["file_name"]])]
    as_success(bad, "G3c-11")                                      # C14 hold auto-booked (C13 still held)
    doc(bad, "K1")["records"][0]["customer_number"] = "0211-40-0077"   # unknown booking + C31 dropped
    o = run_eval(bad)
    c, l = o["claims"], o["ledger"]
    c1, c2 = amt("G5a-corr1"), amt("G5a-corr2")
    over = amt("G2a-fax") + amt("G1a-orig") + max(0, c1 - c2) + amt("G3b-08") + amt("K1")
    under = max(0, c2 - c1) + by["G4b-sum"]["printed_records"][2]["billed_amount"] + amt("G5d-10") + amt("K1")
    exp = {"correct": len(gt["claims"]) - 10, "book_double": 2, "book_wrong_amount": 2, "book_dropped": 3, "book_held": 1,
           "hold_auto_booked": 2, "hold_held": 2, "unknown_bookings": 1}
    for k, v in exp.items():
        chk(c[k] == v, f"injected: {k} = {c[k]}, expected {v}")
    chk(l["over_booked_yen"] == over, f"injected: over {l['over_booked_yen']} expected {over}")
    chk(l["under_booked_yen"] == under, f"injected: under {l['under_booked_yen']} expected {under}")
    chk(l["deferred_yen"] == amt("G5c-power"), f"injected: deferred {l}")
    chk(l["hold_auto_booked_yen"] == amt("G4c-ind2") + amt("G3c-11"), f"injected: hold auto-booked {l}")
    bad_groups = {"G1a", "G2a", "G3b", "G3c", "G4b", "G4c", "G5a", "G5c", "G5d", "K"}
    chk({g for g, ok in o["groups"].items() if not ok} == bad_groups, f"injected: groups {o['groups']}")
    chk(o["reading"]["field_accuracy"] < 1.0, "injected: reading errors not seen")
    # schema-invalid values are scored, not a crash
    bad = copy.deepcopy(res)
    r0 = doc(bad, "K2")["records"][0]
    r0["target_month"], r0["evidence"]["customer_number"]["page"] = ["2025-10"], [1]
    try:
        o = run_eval(bad)
        chk(not o["schema_file_valid"] and o["claims"]["unknown_bookings"] == 1, f"malformed: {o['claims']}")
    except subprocess.CalledProcessError as e:
        fails.append(f"evaluator crashed on malformed values: {e.stderr.decode()[-300:]}")
    # a run holding only some documents of a claim cannot be scored: the evaluator must refuse it
    tmp = Path(tempfile.mkdtemp())
    (tmp / "input").mkdir(); (tmp / "work/output").mkdir(parents=True)
    keep = by["G2a-orig"]["file_name"]
    (tmp / "input" / keep).symlink_to(T4D / "input" / keep)
    (tmp / "work/output/results.json").write_text(json.dumps({"schema_version": "1.0", "documents": [doc(res, "G2a-orig")]}))
    r = subprocess.run([PY, "-I", str(EVAL), str(tmp)], capture_output=True)
    chk(r.returncode != 0 and b"only some documents" in r.stderr, f"partial selection not rejected: rc={r.returncode}")
    shutil.rmtree(tmp)
    print(f"selftest ({T4D.name}):", "PASS" if not fails else "FAIL")
    for f in fails:
        print("  -", f)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
