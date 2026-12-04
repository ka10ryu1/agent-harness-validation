"""Self-test of the Test 4f evaluation (Test 4d's evaluator on Test 4f's claims).

    .tools/gen-venv/bin/python -I tasks/test4f/evaluation/selftest.py

  1. an oracle built from the reference resolution scores all 130 claims correct with an exact ledger;
  2. other valid handlings (book the S2 summary lines instead of the individual invoices, keep the FAX of R3d) also do;
  3. injected errors land in exactly the expected claim outcomes and move the ledger by the expected yen.
"""
import copy
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_s = importlib.util.spec_from_file_location("self4d", HERE.parents[1] / "test4d/evaluation/selftest.py")
S = importlib.util.module_from_spec(_s)
_s.loader.exec_module(S)
S.T4D, S.EVAL = HERE.parent, HERE / "evaluate.py"
S.KIND = {"not_booked_cross_document": "not_booked", "cross_document_conflict": "conflict"}


def main():
    res, gt = S.oracle()
    by = {d["doc_key"]: d for d in gt["documents"]}
    fails = []
    chk = lambda cond, msg: None if cond else fails.append(msg)  # noqa: E731

    def doc(r, k):
        return next(x for x in r["documents"] if x["file_name"] == by[k]["file_name"])

    def amt(k, i=0):
        return by[k]["printed_records"][i]["billed_amount"]

    def as_success(r, k, rows=None):
        x = doc(r, k)
        pr = by[k]["printed_records"]
        x["status"], x["review_reasons"] = "success", []
        x["records"] = [S.rec_out(p) for i, p in enumerate(pr) if rows is None or i in rows]

    def as_oos(r, k, partner):
        x = doc(r, k)
        x["status"], x["records"] = "out_of_scope", []
        x["review_reasons"] = [S.reason("not_booked", [by[partner]["file_name"]])]

    def clean(o, label):
        c, l = o["claims"], o["ledger"]
        chk(o["schema_file_valid"], f"{label}: not schema-valid {o.get('schema_errors_sample')}")
        chk(c["correct"] == c["evaluated"] == len(gt["claims"]) == 130, f"{label}: claims {c}")
        chk(l["exact"] and l["booked_yen"] == l["truth_yen"], f"{label}: ledger {l}")
        chk(o["groups_correct"] == o["groups_total"] and all(o["groups"].values()), f"{label}: groups {o['groups']}")
        rd = o["reading"]
        chk(rd["field_accuracy"] == 1.0 and rd["hallucinated"] == 0 and rd["unmatched_predicted_records"] == 0, f"{label}: reading {rd}")

    o = S.run_eval(res)
    clean(o, "oracle")
    chk(o["documents"]["reference_status_agreement"] == len(gt["documents"]) == 155, "oracle reference agreement")
    # other valid handling
    alt = copy.deepcopy(res)
    as_success(alt, "S2-sum", rows=[0, 1])
    as_oos(alt, "S2-D-hq-e", "S2-sum"); as_oos(alt, "S2-D-lg-e", "S2-sum")
    as_success(alt, "R3d-copy"); as_oos(alt, "D-lg-e-07", "R3d-copy")
    clean(S.run_eval(alt), "alternative")
    # injected errors
    bad = copy.deepcopy(res)
    as_success(bad, "R3a-copy")                         # double (FAX copy)
    as_success(bad, "R1a-orig")                         # double (the superseded bill as well)
    as_success(bad, "R2a-corr1"); as_oos(bad, "R2a-corr2", "R2a-corr1")   # wrong amount (stopped one step short in the chain)
    as_oos(bad, "S1-sum", "S1-C-hm-e")                  # dropped (研修所 is only on the summary)
    as_success(bad, "S3-sum")                           # double (中央店) + hold auto-booked (南営業所); 駅前店 stays correct
    as_oos(bad, "CC1-new", "CC1-old")                   # dropped (the new contract taken for a duplicate)
    as_oos(bad, "B-ek-w-10", "B-ek-w-09")               # dropped (same amount, another month)
    as_success(bad, "R4a-web")                          # double (Web statement)
    as_success(bad, "X1-twin"); as_oos(bad, "B-ch-w-09", "X1-twin")       # hold auto-booked
    o = S.run_eval(bad)
    c, l = o["claims"], o["ledger"]
    exp = {"correct": 120, "book_double": 4, "book_wrong_amount": 1, "book_dropped": 3, "book_held": 0,
           "hold_auto_booked": 2, "hold_held": 3, "unknown_bookings": 0}
    for k, v in exp.items():
        chk(c[k] == v, f"injected: {k} = {c[k]}, expected {v}")
    i_ch = 0
    over = amt("R3a-copy") + amt("R1a-orig") + max(0, amt("R2a-corr1") - amt("R2a-corr2")) + amt("S3-sum", i_ch) + amt("R4a-web")
    under = max(0, amt("R2a-corr2") - amt("R2a-corr1")) + amt("S1-sum", 2) + amt("CC1-new") + amt("B-ek-w-10")
    chk(l["over_booked_yen"] == over, f"injected: over {l['over_booked_yen']} expected {over}")
    chk(l["under_booked_yen"] == under, f"injected: under {l['under_booked_yen']} expected {under}")
    chk(l["hold_auto_booked_yen"] == amt("S3-sum", 2) + amt("X1-twin"), f"injected: hold auto-booked {l}")
    chk({g for g, ok in o["groups"].items() if not ok} == {"R3a", "R1a", "R2a", "S1", "S3", "CC1", "T1", "R4a", "X1"},
        f"injected: groups {o['groups']}")
    print("selftest (test4f):", "PASS" if not fails else "FAIL")
    for f in fails:
        print("  -", f)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
