"""Generate the Test 4d synthetic invoices: cross-document consistency under ABSTRACT rules.

    .tools/gen-venv/bin/python -I tasks/test4d/generator/generate.py [--seed 20261205]

The 34 Test 4c documents are drawn again with the same seed (their PDFs and file names are byte-identical to
tasks/test4c/input), and 10 documents in 4 new groups (G5) are appended:
  G5a  a correction of a correction (original, correction, second correction)
  G5b  a correction mixed with a duplicate (original, correction, a FAX copy of the correction)
  G5c  one customer number, one site, one month, two contracts (two valid claims; NOT a conflict)
  G5d  two consecutive months with the same usage and amount (two valid claims; NOT a duplicate)

Business rule §9 of Test 4d states only the goals (book every claim once with the right amount; send cross-document
contradictions to review), so the ground truth is defined per CLAIM, not per document:
  claim = (issuer, customer number, contract number, target month)
  action = "book" with the amount that should be booked once, or "hold" (no auto-booking; a person must look).
The claims are derived from a reference resolution (Test 4c's §9 applied to the documents) and checked: every printed
record maps to exactly one claim, no claim is booked twice by the reference, no claim is both booked and held.
The reference per-document status is stored for information only; any per-document handling that yields the right
claim outcomes is correct (e.g. which of two identical copies is kept does not matter).

Outputs: input/<opaque>.pdf, ground_truth/{ground_truth,manifest,verification}.json, generator/build/ (git-ignored).
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import random
import shutil
import sys
import unicodedata
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
T4C_GEN = HERE.parents[1] / "test4c" / "generator" / "generate.py"
_spec = importlib.util.spec_from_file_location("gen4c", T4C_GEN)
G4C = importlib.util.module_from_spec(_spec)
sys.modules["gen4c"] = G4C
_spec.loader.exec_module(G4C)          # loads Test 4b (G4C.G4B) and Test 4 (G4C.G4)
G4, G4B = G4C.G4, G4C.G4B
D, Rec, Item, Doc = G4.D, G4.Rec, G4.Item, G4.Doc
ISSUERS, CUSTOMERS = G4.ISSUERS, G4.CUSTOMERS
HYPH = "‐‑‒–—―−－ｰー─"


def n_id(s):
    if s is None:
        return ""
    s = re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(s)))
    return re.sub(f"[{HYPH}]", "-", s).upper()


def claim_key(issuer, rec):
    return (issuer, n_id(rec["customer_number"]), n_id(rec["contract_number"]), rec["target_month"])


# ====================================================================== the new G5 documents
def docs_g5(seed: int) -> list[Doc]:
    out: list[Doc] = []

    def R_(key):
        return random.Random(f"{seed}:{key}")

    def mk(key, cat, util, iss, layout, style, render, recs, cust, rel, **kw):
        i = ISSUERS[iss]
        cn, cp, ca = cust
        d = Doc(key, cat, util, i[0], i[1], i[2], cn, cp, ca, copy.deepcopy(recs), layout, style, render, **kw)
        d.extra.setdefault("reg_no", G4.regno(random.Random(f"{seed}:{iss}:reg")))   # same per-issuer number as Test 4c
        d.extra["rel"] = rel
        out.append(d)
        return d

    VEC = {"mode": "vector"}

    def SCAN(**k):
        return {"mode": "scan", "dpi": 200, "quality": 72, "strength": 0.9, **k}

    # ---------- G5a: original -> correction -> second correction (only the last is booked)
    r = R_("G5a"); u = 1420
    it0, t0, x0 = G4.elec_lowv_incl(r, u, kva=10)
    it1 = G4C.with_fuel_rate(it0, u, -0.52); t1, x1 = G4C.retax(it1)
    it2 = G4C.with_fuel_rate(it0, u, -0.47); t2, x2 = G4C.retax(it2)
    assert len({t0, t1, t2}) == 3
    cust = CUSTOMERS[1]
    base = dict(plan="従量電灯C", capacity="10kVA", spid=G4.spid(r), site_addr="東和県あさひ市南町6-2", meter_date=D(2025, 10, 31),
                debit_date=D(2025, 11, 26))
    rec = lambda bd, tot, it: Rec("あさひ南営業所", "7700733019", "MS-0073301", bd, D(2025, 10, 1), D(2025, 10, 30), (2025, 10),  # noqa: E731
                                  u, "kWh", tot, it)
    mk("G5a-orig", "correction_chain", "electricity", "e2", "elec_notice", {"font": "G", "date": "slash", "month": "kanji"}, VEC,
       [rec(D(2025, 11, 4), t0, it0)], cust, {"group": "G5a", "role": "superseded"}, extra={**base, "tax_ref": x0})
    mk("G5a-corr1", "correction_chain", "electricity", "e2", "elec_notice",
       {"font": "G", "date": "slash", "month": "kanji", "title": "【訂正版】電気ご使用量のお知らせ 兼 ご請求書"}, SCAN(),
       [rec(D(2025, 11, 11), t1, it1)], cust, {"group": "G5a", "role": "superseded"},
       extra={**base, "tax_ref": x1,
              "notes": ["※ 本書は 2025年11月4日付でお送りした請求書を訂正するものです（訂正理由：燃料費調整単価の誤り）。",
                        "　 先にお送りした請求書は破棄してください。"]},
       note="first correction of G5a-orig, itself corrected again by G5a-corr2")
    mk("G5a-corr2", "correction_chain", "electricity", "e2", "elec_notice",
       {"font": "G", "date": "slash", "month": "kanji", "title": "【再訂正版】電気ご使用量のお知らせ 兼 ご請求書"}, VEC,
       [rec(D(2025, 11, 19), t2, it2)], cust, {"group": "G5a", "role": "corrected"},
       extra={**base, "tax_ref": x2,
              "notes": ["※ 2025年11月11日付の訂正版にも誤りがありましたので、再度訂正いたします（燃料費調整単価 −0.52円 → −0.47円）。",
                        "　 2025年11月4日付・11月11日付の請求書は破棄してください。口座振替は本書の金額で行います。"]},
       note="second correction: the only one booked")

    # ---------- G5b: original + correction + a FAX copy of the correction (book the corrected amount once)
    u0, u1, prev = 74, 47, 8810
    i0, t0, x0 = G4.water_items(u0, 25)
    i1, t1, x1 = G4.water_items(u1, 25)
    cust = CUSTOMERS[4]
    wb = dict(tap_no="IZ-25-0418", site_addr="西海県いずみ市港町3-12", meter_date=D(2025, 9, 12), meter_prev=prev)
    rec = lambda bd, uu, tot, it: Rec("いずみ港町倉庫", "0233-27-4410", None, bd, D(2025, 8, 13), D(2025, 9, 11), (2025, 9),  # noqa: E731
                                      uu, "m3", tot, it)
    mk("G5b-orig", "correction_duplicate", "water", "w2", "water_notice", {"font": "M", "date": "kanji", "month": "kanji"}, VEC,
       [rec(D(2025, 9, 24), u0, t0, i0)], cust, {"group": "G5b", "role": "superseded"},
       extra={**wb, "tax_ref": x0, "meter_now": prev + u0})
    corr_notes = ["※ 検針値の読み誤りがありましたので、2025年9月24日発行のお知らせを訂正いたします（今回指針 8,884 → 8,857）。",
                  "　 先にお送りしたお知らせは無効です。"]
    style_c = {"font": "M", "date": "kanji", "month": "kanji", "title": "水道料金・下水道使用料のお知らせ（訂正）"}
    mk("G5b-corr", "correction_duplicate", "water", "w2", "water_notice", style_c, VEC,
       [rec(D(2025, 10, 6), u1, t1, i1)], cust, {"group": "G5b", "role": "corrected"},
       extra={**wb, "tax_ref": x1, "meter_now": prev + u1, "notes": corr_notes})
    mk("G5b-corrfax", "correction_duplicate", "water", "w2", "water_notice", style_c,
       {"mode": "fax", "dpi": 200, "header": "2025/10/07 09:15  FROM:0120-000-627 西海県いずみ広域水道企業団 料金課  P.{p:03d}/{n:03d}"},
       [rec(D(2025, 10, 6), u1, t1, i1)], cust, {"group": "G5b", "role": "corr_dup"},
       extra={**wb, "tax_ref": x1, "meter_now": prev + u1, "notes": corr_notes},
       note="FAX copy of the correction: the corrected amount is booked once")

    # ---------- G5c: one customer number / site / month, two contracts -> two valid claims
    r = R_("G5c")
    ia, ta, xa = G4.elec_lowv_incl(r, 846, kva=12)
    ib, tb, _ = G4.elec_power_excl(r, 3120, 30)
    cust = CUSTOMERS[5]
    common = dict(site_addr="東和県あさひ市北町11-4", meter_date=D(2025, 11, 4), debit_date=D(2025, 12, 1))
    mk("G5c-lamp", "two_contracts", "electricity", "e1", "elec_notice", {"font": "G", "date": "kanji"}, VEC,
       [Rec("あさひ北工場", "0012930417", "K-2201-13310", D(2025, 11, 7), D(2025, 10, 3), D(2025, 11, 3), (2025, 10), 846, "kWh", ta, ia)],
       cust, {"group": "G5c", "role": "contract"},
       extra={**common, "plan": "従量電灯C", "capacity": "12kVA", "spid": G4.spid(r), "tax_ref": xa})
    mk("G5c-power", "two_contracts", "electricity", "e1", "elec_notice", {"font": "G", "date": "kanji"}, SCAN(),
       [Rec("あさひ北工場", "0012930417", "K-2201-13311", D(2025, 11, 7), D(2025, 10, 3), D(2025, 11, 3), (2025, 10), 3120, "kWh", tb, ib)],
       cust, {"group": "G5c", "role": "contract"},
       extra={**common, "plan": "低圧電力", "capacity": "30kW", "spid": G4.spid(r)},
       note="same customer number, site and month as G5c-lamp but another contract: both are booked")

    # ---------- G5d: consecutive months, identical usage and amount -> two valid claims
    u = 33
    it, tot, tax = G4.water_items(u, 20)
    cust = CUSTOMERS[3]
    prev = 30120
    for m, bd, s_, e_ in [(9, D(2025, 9, 16), D(2025, 8, 7), D(2025, 9, 5)), (10, D(2025, 10, 15), D(2025, 9, 6), D(2025, 10, 6))]:
        mk(f"G5d-{m:02d}", "same_amount_months", "water", "w3", "water_notice", {"font": "M", "date": "reiwa", "month": "reiwa"}, VEC,
           [Rec("あさひ駅前店", "06-415-2207", None, bd, s_, e_, (2025, m), u, "m3", tot, it)], cust, {"group": "G5d", "role": "month"},
           extra={"tax_ref": tax, "tap_no": "AS-25-2207", "site_addr": "東和県あさひ市駅前通り2-1",
                  "meter_date": e_ + (D(2025, 1, 2) - D(2025, 1, 1)), "meter_prev": prev, "meter_now": prev + u},
           note="same usage and amount as the other month: not a duplicate")
        prev += u
    return out


# ====================================================================== reference resolution (per document)
def resolve(ds: list[Doc], names: dict[str, str]) -> dict[str, dict]:
    """Test 4c's §9 resolution for the Test 4c groups and G5a; G5b-G5d resolved here."""
    own = {"G5b", "G5c", "G5d"}
    res = G4C.resolve([d for d in ds if d.extra["rel"].get("group") not in own], names)
    for d in ds:
        if d.extra["rel"].get("group") in own:
            res[d.key] = {"status": d.status, "reasons": list(d.reasons), "related": [], "keep": None}
    by = {d.key: d for d in ds}
    if "G5b-corr" in by:
        res["G5b-orig"].update(status="out_of_scope", reasons=["superseded"], related=[names["G5b-corr"]])
        res["G5b-corrfax"].update(status="out_of_scope", reasons=["duplicate"], related=[names["G5b-corr"]])
    return res


# ====================================================================== claims
def claims_for(ds: list[Doc], truths: dict[str, dict], res: dict[str, dict], names: dict[str, str]):
    """Claims from the printed records and the reference resolution; consistency problems are returned."""
    errs, claims = [], {}
    for d in ds:
        t = truths[d.key]
        for j, r in enumerate(t["printed_records"]):
            k = claim_key(d.issuer, r)
            c = claims.setdefault(k, {"issuer": d.issuer, "customer_number": r["customer_number"],
                                      "contract_number": r["contract_number"], "target_month": r["target_month"],
                                      "site_name": r["site_name"], "group": d.extra["rel"].get("group"),
                                      "files": [], "book": [], "hold": []})
            c["files"].append({"file_name": names[d.key], "doc_key": d.key, "record_index": j, "billed_amount": r["billed_amount"]})
            st, keep = res[d.key]["status"], res[d.key]["keep"]
            kept = keep is None or j in keep
            if st == "success" and kept:
                c["book"].append((d.key, r["billed_amount"]))
            elif st == "needs_review" and kept:
                c["hold"].append(d.key)
    out = []
    for k, c in claims.items():
        tag = f"claim {c['site_name']} {c['customer_number']} {c['contract_number']} {c['target_month']}"
        if c["book"] and c["hold"]:
            errs.append(f"{tag}: both booked {c['book']} and held {c['hold']}")
        if len(c["book"]) > 1:
            errs.append(f"{tag}: booked twice by the reference {c['book']}")
        if not c["book"] and not c["hold"]:
            errs.append(f"{tag}: neither booked nor held")
        if None in (c["customer_number"], c["target_month"]):
            errs.append(f"{tag}: key value not printed")
        action = "book" if c["book"] else "hold"
        out.append({"claim_id": None, "issuer": c["issuer"], "customer_number": c["customer_number"],
                    "contract_number": c["contract_number"], "target_month": c["target_month"], "site_name": c["site_name"],
                    "group": c["group"], "action": action,
                    "amount": c["book"][0][1] if c["book"] else None,
                    "booked_by_reference": c["book"][0][0] if c["book"] else None,
                    "held_by_reference": c["hold"], "files": c["files"]})
    out.sort(key=lambda c: (c["group"] or "~", c["customer_number"], c["contract_number"] or "", c["target_month"]))
    for i, c in enumerate(out):
        c["claim_id"] = f"C{i + 1:02d}"
    # distinct claims must not collapse to one key for the evaluator's matching (customer number + month [+ contract])
    seen = {}
    for c in out:
        seen.setdefault((n_id(c["customer_number"]), c["target_month"]), []).append(c)
    for k, cs in seen.items():
        if len(cs) > 1 and len({n_id(c["contract_number"]) for c in cs}) != len(cs):
            errs.append(f"claims {[c['claim_id'] for c in cs]} share customer number, month and contract")
    return out, errs


def g5_checks(ds, truths) -> list[str]:
    errs = []
    key = {d.key: d for d in ds}
    r0 = lambda k: key[k].records[0]  # noqa: E731
    a = [r0(k).billed_amount for k in ("G5a-orig", "G5a-corr1", "G5a-corr2")]
    bds = [r0(k).billing_date for k in ("G5a-orig", "G5a-corr1", "G5a-corr2")]
    if len(set(a)) != 3 or not bds[0] < bds[1] < bds[2]:
        errs.append("G5a: corrections not distinguishable")
    o, c, f = r0("G5b-orig"), r0("G5b-corr"), r0("G5b-corrfax")
    if o.billed_amount == c.billed_amount or (c.billed_amount, c.usage_amount) != (f.billed_amount, f.usage_amount):
        errs.append("G5b: correction / copy values wrong")
    x, y = r0("G5c-lamp"), r0("G5c-power")
    if (x.customer_number, x.site_name, x.target_month) != (y.customer_number, y.site_name, y.target_month) \
            or x.contract_number == y.contract_number or x.billed_amount == y.billed_amount:
        errs.append("G5c: not two contracts of one customer / site / month")
    for k in ("G5c-lamp", "G5c-power"):
        if truths[k]["printed_records"][0]["contract_number"] is None:
            errs.append(f"{k}: contract number not printed")
    p, q = r0("G5d-09"), r0("G5d-10")
    if (p.billed_amount, p.usage_amount) != (q.billed_amount, q.usage_amount) or p.target_month == q.target_month \
            or key["G5d-09"].extra["meter_now"] != key["G5d-10"].extra["meter_prev"]:
        errs.append("G5d: not two continuous months with the same amount")
    return errs


# ====================================================================== main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE.parent))
    ap.add_argument("--seed", type=int, default=20261205)
    a = ap.parse_args()
    out = Path(a.out)
    inp, gt, build_dir = out / "input", out / "ground_truth", HERE / "build"
    for p in (inp, build_dir):
        if p.exists():
            shutil.rmtree(p)
        p.mkdir(parents=True)
    gt.mkdir(parents=True, exist_ok=True)
    names_rng = random.Random(f"{a.seed}:names")
    ds = G4C.docs(a.seed) + docs_g5(a.seed)      # Test 4c's documents first: same names and PDFs as tasks/test4c/input
    names, used = {}, set()
    for d in ds:
        while True:
            n = f"{names_rng.getrandbits(40):010x}.pdf"
            if n not in used:
                used.add(n); names[d.key] = n
                break
    res = resolve(ds, names)
    truths, manifest, problems = {}, [], []
    import fitz
    for d in ds:
        final = inp / names[d.key]
        vec, b, hidden = G4B.build(d, build_dir, final, random.Random(f"{a.seed}:render:{d.key}"))
        t = G4.truth_for(d, b, names[d.key])
        problems += G4B.verify(d, b, vec, final, t)          # Test 4 / 4b checks on the document itself
        e = t["expected"]
        t["printed_records"] = e.pop("records")              # every record the document prints (a reading truth)
        t["printed_totals"] = e.pop("totals")
        t["reference"] = {"status": res[d.key]["status"], "reasons": res[d.key]["reasons"], "related_files": res[d.key]["related"],
                          "kept_record_indices": res[d.key]["keep"],
                          "note": "Test 4c's explicit §9 applied; for information only - Test 4d is scored per claim"}
        e.pop("status"); e.pop("accepted_review_reasons")
        t["relation"] = dict(d.extra["rel"])
        truths[d.key] = t
        with fitz.open(final) as doc:
            npages = doc.page_count
        manifest.append({"file_name": names[d.key], "doc_key": d.key, "category": d.category, "document_type": d.utility,
                         "render": d.render["mode"], "pages": npages, "sha256": hashlib.sha256(final.read_bytes()).hexdigest()})
        print(f"{d.key:12s} {d.category:22s} {d.render['mode']:6s} ref={res[d.key]['status']:12s} -> {names[d.key]}", file=sys.stderr)
    # Test 4c's printed-relation checks (they only look at the Test 4c keys) and the G5 checks
    c4 = [t | {"expected": {**t["expected"], "accepted_review_reasons": res[k]["reasons"], "related_files": res[k]["related"]}}
          for k, t in truths.items()]
    problems += G4C.cross_checks(ds, c4, names)
    problems += g5_checks(ds, truths)
    claims, cerr = claims_for(ds, truths, res, names)
    problems += cerr
    # the Test 4c documents must be byte-identical to tasks/test4c/input
    man4c = {m["doc_key"]: m for m in json.loads((HERE.parents[1] / "test4c/ground_truth/manifest.json").read_text())}
    for m in manifest:
        o = man4c.get(m["doc_key"])
        if o and (o["file_name"], o["sha256"]) != (m["file_name"], m["sha256"]):
            problems.append(f"{m['doc_key']}: differs from the Test 4c document")
    docs_out = sorted(truths.values(), key=lambda t: t["file_name"])
    manifest.sort(key=lambda m: m["file_name"])
    (gt / "ground_truth.json").write_text(json.dumps({"seed": a.seed, "claims": claims, "documents": docs_out}, ensure_ascii=False, indent=1))
    (gt / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1))
    (gt / "verification.json").write_text(json.dumps({"problems": problems}, ensure_ascii=False, indent=1))
    nb = sum(c["action"] == "book" for c in claims)
    print(json.dumps({"documents": len(docs_out), "claims": len(claims), "book": nb, "hold": len(claims) - nb,
                      "book_yen": sum(c["amount"] for c in claims if c["action"] == "book"), "problems": problems},
                     ensure_ascii=False, indent=1))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
