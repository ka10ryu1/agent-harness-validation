"""Self-test of the Test 4c evaluation: an oracle built from the ground truth scores 100 % with an exact ledger; injected
cross-document errors are detected and the booked amounts move by exactly the right number of yen.

    .tools/gen-venv/bin/python -I tasks/test4c/evaluation/selftest.py
"""
import copy
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
T4C = HERE.parent
PY = sys.executable
_s = importlib.util.spec_from_file_location("selftest4", T4C.parent / "test4/evaluation/selftest.py")
S4 = importlib.util.module_from_spec(_s)
_s.loader.exec_module(S4)
S4.ROOT = T4C


def oracle():
    res, gt = S4.oracle()
    exp = {d["file_name"]: d["expected"] for d in gt["documents"]}
    for d in res["documents"]:
        e = exp[d["file_name"]]
        for r in d["review_reasons"]:
            r["related_files"] = list(e["related_files"])
    return res, gt


def run_eval(res):
    tmp = Path(tempfile.mkdtemp())
    (tmp / "input").mkdir()
    for p in (T4C / "input").glob("*.pdf"):
        (tmp / "input" / p.name).symlink_to(p)
    (tmp / "work/output").mkdir(parents=True)
    (tmp / "work/output/results.json").write_text(json.dumps(res, ensure_ascii=False))
    subprocess.run([PY, "-I", str(HERE / "evaluate.py"), str(tmp)], check=True, capture_output=True)
    out = json.loads((tmp / "evaluation.json").read_text())
    shutil.rmtree(tmp)
    return out


def main():
    res, gt = oracle()
    key = {d["file_name"]: d["doc_key"] for d in gt["documents"]}
    byk = {d["doc_key"]: d for d in gt["documents"]}
    fails = []
    chk = lambda cond, msg: None if cond else fails.append(msg)  # noqa: E731
    o = run_eval(res)
    c = o["test4c_checks"]
    chk(o["schema_file_valid"], f"oracle not schema-valid: {o['schema_errors_sample']}")
    chk(o["doc_exact_match_rate"] == 1.0, f"oracle exact {o['doc_exact_match_rate']}")
    chk(o["field_micro"]["accuracy"] == 1.0, "oracle field accuracy")
    chk(c["relation_status_ok"] == c["relation_reason_ok"] == c["relation_related_ok"] == c["relation_docs"] > 0, f"oracle relations {c}")
    chk(c["over_booked_yen"] == 0 and c["under_booked_yen"] == 0 and c["ledger_pred_yen"] == c["ledger_truth_yen"], f"oracle ledger {c}")
    chk(c["groups_correct"] == c["groups"], f"oracle groups {c}")
    # injected errors
    bad = copy.deepcopy(res)
    over = under = 0
    for d in bad["documents"]:
        k = key[d["file_name"]]
        t = byk[k]
        if k == "G2a-fax":                       # a duplicate booked again
            d["status"], d["review_reasons"] = "success", []
            src = byk["G2a-orig"]["expected"]["records"][0]
            d["records"] = [{**next(x for x in res["documents"] if key[x["file_name"]] == "G2a-orig")["records"][0]}]
            over += src["billed_amount"]
        if k == "G1a-orig":                      # the superseded invoice kept instead of being replaced
            d["status"], d["review_reasons"] = "success", []
        if k == "G4a-sum":                       # a covered summary booked as well (3 spurious rows)
            d["status"], d["review_reasons"] = "success", []
        if k == "G3b-09":                        # arrears included in the September amount
            d["records"][0]["billed_amount"] += byk["G3b-08"]["expected"]["records"][0]["billed_amount"]
        if k == "G2d-a":                         # related file missing
            d["review_reasons"][0]["related_files"] = []
        if k == "G2b-photo":                     # the valid copy dropped as a duplicate
            d["status"], d["review_reasons"], d["records"] = "out_of_scope", [{"code": "duplicate", "detail": "x"}], []
            under += t["expected"]["records"][0]["billed_amount"]
    o = run_eval(bad)
    c = o["test4c_checks"]
    chk(c["over_booked_records"] == 1 and c["over_booked_yen"] == over, f"over-booking {c} expected {over}")
    chk(c["under_booked_records"] == 1 and c["under_booked_yen"] == under, f"under-booking {c} expected {under}")
    chk(c["relation_status_ok"] == c["relation_docs"] - 3, f"relation status {c}")   # G2a-fax, G1a-orig, G4a-sum
    chk(c["relation_related_ok"] == c["relation_docs"] - 4, f"related {c}")          # G2d-a, and the 3 docs that lost their reasons
    chk("G3b-09" in o["bpo"]["silent_error_docs"], f"arrears not detected {o['bpo']['silent_error_docs']}")
    chk(c["groups_correct"] == c["groups"] - 6, f"groups {c}")                       # G1a G2a G2b G2d G3b G4a
    # schema-invalid reason codes (unhashable) are scored as wrong, not a crash
    bad = copy.deepcopy(res)
    d = next(x for x in bad["documents"] if key[x["file_name"]] == "G2d-a")
    d["review_reasons"][0]["code"] = []
    try:
        o = run_eval(bad)
        c = o["test4c_checks"]
        chk(not o["schema_file_valid"], "malformed code not flagged by the schema check")
        chk(c["relation_reason_ok"] == c["relation_docs"] - 1, f"malformed code {c}")
    except subprocess.CalledProcessError as e:
        fails.append(f"evaluator crashed on a malformed reason code: {e.stderr.decode()[-300:]}")
    print("selftest (test4c):", "PASS" if not fails else "FAIL")
    for f in fails:
        print("  -", f)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
