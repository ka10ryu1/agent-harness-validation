"""Generate the Test 4c synthetic invoices: cross-document consistency (corrections, duplicates, consecutive months,
summary vs individual invoices), their ground truth, and the printed-vs-truth checks.

    .tools/gen-venv/bin/python -I tasks/test4c/generator/generate.py [--seed 20261205]

Each document is drawn with Test 4 / 4b layouts and renderers (evidence registration unchanged). Every document carries
a relation role; after the opaque file names are assigned, resolve() applies business rule §9 to set the expected status,
accepted review reasons, expected related_files and (for summary invoices) which records remain. The file names must be
known first because rule §9.3 breaks duplicate ties by file name.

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
from pathlib import Path

HERE = Path(__file__).resolve().parent
T4B_GEN = HERE.parents[1] / "test4b" / "generator" / "generate.py"
_spec = importlib.util.spec_from_file_location("gen4b", T4B_GEN)
G4B = importlib.util.module_from_spec(_spec)
sys.modules["gen4b"] = G4B
_spec.loader.exec_module(G4B)          # loads Test 4's generator (G4B.G4) and puts both generator dirs on sys.path
G4 = G4B.G4
D, Rec, Item, Total, Doc = G4.D, G4.Rec, G4.Item, G4.Total, G4.Doc
ISSUERS, CUSTOMERS = G4.ISSUERS, G4.CUSTOMERS
CROSS_CODES = {"superseded", "duplicate", "covered_by_other_documents", "conflicting_documents", "cross_document_inconsistency"}


def retax(items):
    """Total and the 'うち消費税等相当額' reference of tax-inclusive items."""
    tot = sum(i.amount for i in items)
    return tot, tot * 10 // 110


def with_fuel_rate(items, usage, rate):
    out = copy.deepcopy(items)
    for it in out:
        if it.description == "燃料費調整額":
            it.amount, it.rate = int(usage * rate), f"{usage}kWh×{rate:+.2f}円"
    return out


# ====================================================================== the documents
def docs(seed: int) -> list[Doc]:
    out: list[Doc] = []

    def R_(key):
        return random.Random(f"{seed}:{key}")

    def mk(key, cat, util, iss, layout, style, render, recs, cust=None, rel=None, **kw):
        rng = R_(key + "c")
        cn, cp, ca = cust or rng.choice(CUSTOMERS)
        i = ISSUERS[iss]
        d = Doc(key, cat, util, i[0], i[1], i[2], cn, cp, ca, copy.deepcopy(recs), layout, style, render, **kw)
        d.extra.setdefault("reg_no", G4.regno(random.Random(f"{seed}:{iss}:reg")))   # one registration number per issuer
        d.extra["rel"] = rel or {"group": None, "role": "standalone"}
        out.append(d)
        return d

    VEC = {"mode": "vector"}

    def SCAN(**k):
        return {"mode": "scan", "dpi": 200, "quality": 72, "strength": 0.9, **k}

    # ---------- G1: corrections
    r = R_("G1a"); u = 1184
    it0, tot0, tax0 = G4.elec_lowv_incl(r, u, kva=12)
    it1 = with_fuel_rate(it0, u, -0.36)
    tot1, tax1 = retax(it1)
    cust = CUSTOMERS[0]
    base = dict(plan="従量電灯C", capacity="12kVA", spid=G4.spid(r), site_addr="東和県みなと市汐見町4-4", meter_date=D(2025, 8, 29),
                debit_date=D(2025, 9, 26), next_meter=D(2025, 9, 29))
    mk("G1a-orig", "correction", "electricity", "e1", "elec_notice", {"font": "G", "date": "kanji"}, VEC,
       [Rec("汐見町事務所", "0012884105", "K-2201-12046", D(2025, 9, 3), D(2025, 7, 30), D(2025, 8, 28), (2025, 8), u, "kWh", tot0, it0)],
       cust=cust, rel={"group": "G1a", "role": "superseded"}, extra={**base, "tax_ref": tax0})
    mk("G1a-corr", "correction", "electricity", "e1", "elec_notice",
       {"font": "G", "date": "kanji", "title": "【訂正版】電気ご使用量のお知らせ 兼 ご請求書"}, VEC,
       [Rec("汐見町事務所", "0012884105", "K-2201-12046", D(2025, 9, 12), D(2025, 7, 30), D(2025, 8, 28), (2025, 8), u, "kWh", tot1, it1)],
       cust=cust, rel={"group": "G1a", "role": "corrected"},
       extra={**base, "tax_ref": tax1,
              "notes": ["※ 本書は 2025年9月3日付でお送りした請求書を訂正するものです（訂正理由：燃料費調整単価の誤り）。",
                        "　 先にお送りした請求書は破棄してください。口座振替は本書の金額で行います。"]},
       note="corrected version of G1a-orig (fuel adjustment rate), later billing date")
    r = R_("G1b"); u0, u1 = 52, 47
    i0, t0, x0 = G4.water_items(u0, 25)
    i1, t1, x1 = G4.water_items(u1, 25)
    cust = CUSTOMERS[2]
    wb = dict(tap_no="W-7781-44", site_addr="東和県みずほ台市緑町9-9", meter_date=D(2025, 10, 9))
    mk("G1b-orig", "correction", "water", "w1", "water_notice", {"font": "G", "date": "kanji", "month": "kanji"}, VEC,
       [Rec("みずほ台第二倉庫", "03-118-4471", None, D(2025, 10, 16), D(2025, 9, 9), D(2025, 10, 8), (2025, 10), u0, "m3", t0, i0)],
       cust=cust, rel={"group": "G1b", "role": "superseded"}, extra={**wb, "tax_ref": x0, "meter_now": 18452, "meter_prev": 18400})
    mk("G1b-corr", "correction", "water", "w1", "water_notice",
       {"font": "G", "date": "kanji", "month": "kanji", "title": "水道料金・下水道使用料のお知らせ（訂正）"}, SCAN(),
       [Rec("みずほ台第二倉庫", "03-118-4471", None, D(2025, 10, 27), D(2025, 9, 9), D(2025, 10, 8), (2025, 10), u1, "m3", t1, i1)],
       cust=cust, rel={"group": "G1b", "role": "corrected"},
       extra={**wb, "tax_ref": x1, "meter_now": 18447, "meter_prev": 18400,
              "notes": ["※ 検針値の読み誤りがありましたので、2025年10月16日発行のお知らせを訂正いたします（今回指針 18,452 → 18,447）。",
                        "　 誠に申し訳ございません。先にお送りしたお知らせは無効です。"]},
       note="scanned corrected version of G1b-orig (meter misread)")
    r = R_("G1c")
    it, kg, tot, sub = G4.waste_lines(r, 2025, 9, 5, [("可燃ごみ 収集運搬・処分", 38), ("缶・びん 収集運搬", 45)])
    mk("G1c-corr", "correction", "waste", "x1", "waste_invoice",
       {"font": "G", "date": "slash"}, VEC,
       [Rec("みなと第五倉庫", "C-000744", "WC-2025-0412", D(2025, 10, 14), D(2025, 9, 1), D(2025, 9, 30), (2025, 9), kg, "kg", tot, it)],
       rel={"group": "G1c", "role": "corrected"},
       extra={"invoice_no": "INV-251014-0388（訂正）", "bank": G4.bank(r),
              "notes": ["※ 本書は 2025年10月3日付の請求書（INV-251003-0291）を訂正するものです。訂正前の請求書は破棄してください。"]},
       note="a corrected version whose original is NOT in the input -> processed normally")

    # ---------- G2: duplicates and a conflict
    r = R_("G2a"); u = 2387
    it, tot, _ = G4.elec_power_excl(r, u, 20)
    rec = Rec("港南第三工場", "0012901733", "K-2201-12210", D(2025, 11, 7), D(2025, 10, 6), D(2025, 11, 4), (2025, 10), u, "kWh", tot, it)
    ex = dict(plan="低圧電力", capacity="20kW", spid=G4.spid(r), site_addr="東和県みなと市港南台12-1", meter_date=D(2025, 11, 5),
              debit_date=D(2025, 12, 1))
    cust = CUSTOMERS[3]
    mk("G2a-orig", "duplicate", "electricity", "e1", "elec_notice", {"font": "G", "date": "kanji"}, VEC, [rec], cust=cust,
       rel={"group": "G2a", "role": "dup", "marked": False}, extra=dict(ex))
    mk("G2a-fax", "duplicate", "electricity", "e1", "elec_notice", {"font": "G", "date": "kanji"},
       {"mode": "fax", "dpi": 200, "header": "2025/11/10 13:52  FROM:0120-000-481 東和電力サービス 料金センター  P.{p:03d}/{n:03d}"},
       [rec], cust=cust, rel={"group": "G2a", "role": "dup", "marked": True}, extra=dict(ex), note="fax copy of G2a-orig")
    r = R_("G2b"); u = 66
    it, tot, tax = G4.water_items(u, 20)
    rec = Rec("ひかり台第三クリニック", "0233-18-9907", None, D(2025, 8, 6), D(2025, 6, 27), D(2025, 7, 28), (2025, 7), u, "m3", tot, it)
    ex = dict(tax_ref=tax, tap_no="H-20-7710", site_addr="西海県ひかり市台町5-1", meter_date=D(2025, 7, 29), meter_now=5231, meter_prev=5165)
    cust = CUSTOMERS[1]
    mk("G2b-scan", "duplicate", "water", "w2", "water_notice", {"font": "M", "date": "kanji", "month": "kanji"}, SCAN(), [rec], cust=cust,
       rel={"group": "G2b", "role": "dup", "marked": False}, extra=dict(ex))
    mk("G2b-photo", "duplicate", "water", "w2", "water_notice", {"font": "M", "date": "kanji", "month": "kanji"},
       {"mode": "photo", "dpi": 150, "quality": 78}, [rec], cust=cust, rel={"group": "G2b", "role": "dup", "marked": False}, extra=dict(ex),
       note="the same sheet scanned and photographed: tie broken by file name (rule 9.3(3))")
    r = R_("G2c")
    it, kg, tot, sub = G4.waste_lines(r, 2025, 10, 6, [("可燃ごみ 収集運搬", 34), ("木くず 処分", 28)])
    rec = Rec("ひかり資材置場", "G-007219", "GF-2024-0510", D(2025, 11, 7), D(2025, 10, 1), D(2025, 10, 31), (2025, 10), kg, "kg", tot, it)
    cust = CUSTOMERS[4]
    mk("G2c-orig", "duplicate", "waste", "x3", "waste_invoice", {"font": "M", "date": "kanji"}, VEC, [rec], cust=cust,
       rel={"group": "G2c", "role": "dup", "marked": False}, extra={"invoice_no": "GF-1107-305", "bank": "みらい銀行 港南支店 普通 4471902"})
    mk("G2c-reissue", "duplicate", "waste", "x3", "waste_invoice", {"font": "M", "date": "kanji"}, VEC, [rec], cust=cust,
       rel={"group": "G2c", "role": "dup", "marked": True},
       extra={"invoice_no": "GF-1107-305（再発行）", "bank": "みらい銀行 港南支店 普通 4471902",
              "notes": ["【再発行】再発行日 2025年11月20日。お客さまのお申し出により再発行しました。内容は 2025年11月7日発行分と同一です。"]},
       note="reissue with identical values: the original is kept (rule 9.3(1))")
    r = R_("G2d"); ua, ub = 58, 85
    ia, ta, xa = G4.water_items(ua, 25)
    ib, tb, xb = G4.water_items(ub, 25)
    cust = CUSTOMERS[5]
    wd = dict(tap_no="AS-25-3302", site_addr="東和県あさひ市中央8-1", meter_date=D(2025, 9, 11))
    mk("G2d-a", "conflict", "water", "w3", "water_table", {"font": "M", "date": "kanji"}, VEC,
       [Rec("あさひ中央第二店", "000732266", None, D(2025, 9, 19), D(2025, 8, 12), D(2025, 9, 10), (2025, 9), ua, "m3", ta, ia)],
       cust=cust, rel={"group": "G2d", "role": "conflict"}, extra={**wd, "tax_ref": xa})
    mk("G2d-b", "conflict", "water", "w3", "water_table", {"font": "M", "date": "kanji"}, SCAN(),
       [Rec("あさひ中央第二店", "000732266", None, D(2025, 9, 19), D(2025, 8, 12), D(2025, 9, 10), (2025, 9), ub, "m3", tb, ib)],
       cust=cust, rel={"group": "G2d", "role": "conflict"}, extra={**wd, "tax_ref": xb},
       note="same customer / site / month, different usage and amount, no correction marker -> both needs_review")

    # ---------- G3: consecutive months
    cust = CUSTOMERS[2]
    prev = 15000
    for k, (m, u, bd, s_, e_) in enumerate([(7, 41, D(2025, 7, 17), D(2025, 6, 10), D(2025, 7, 9)),
                                           (8, 38, D(2025, 8, 18), D(2025, 7, 10), D(2025, 8, 7)),
                                           (9, 45, D(2025, 9, 17), D(2025, 8, 8), D(2025, 9, 8))]):
        it, tot, tax = G4.water_items(u, 20)
        mk(f"G3a-{m:02d}", "consecutive", "water", "w1", "water_notice", {"font": "G", "date": "reiwa", "month": "reiwa"},
           SCAN() if m == 8 else VEC,
           [Rec("緑町店", "05-366-5774", None, bd, s_, e_, (2025, m), u, "m3", tot, it)], cust=cust,
           rel={"group": "G3a", "role": "month"},
           extra={"tax_ref": tax, "tap_no": "M-20-6612", "site_addr": "東和県みずほ台市緑町2-6", "meter_date": e_ + (D(2025, 1, 2) - D(2025, 1, 1)),
                  "meter_prev": prev, "meter_now": prev + u}, note="consecutive months, readings continue -> all success")
        prev += u
    r = R_("G3b")
    cust = CUSTOMERS[0]
    eb = dict(plan="従量電灯C", capacity="10kVA", spid=G4.spid(r), site_addr="東和県みなと市港南台7-7")
    ua, ub = 812, 905
    ia, ta, xa = G4.elec_lowv_incl(r, ua, kva=10)
    ib, tb, xb = G4.elec_lowv_incl(r, ub, kva=10)
    mk("G3b-08", "consecutive", "electricity", "e2", "elec_notice", {"font": "G", "date": "slash", "month": "kanji"}, VEC,
       [Rec("港南台営業所", "7700812257", "MS-0080331", D(2025, 8, 22), D(2025, 7, 18), D(2025, 8, 18), (2025, 8), ua, "kWh", ta, ia)],
       cust=cust, rel={"group": "G3b", "role": "month"},
       extra={**eb, "tax_ref": xa, "meter_date": D(2025, 8, 19), "debit_date": D(2025, 9, 10)})
    mk("G3b-09", "consecutive", "electricity", "e2", "elec_notice",
       {"font": "G", "date": "slash", "month": "kanji", "labels": {"amount": "今回ご請求金額（税込）"}}, VEC,
       [Rec("港南台営業所", "7700812257", "MS-0080331", D(2025, 9, 22), D(2025, 8, 19), D(2025, 9, 17), (2025, 9), ub, "kWh", tb, ib)],
       cust=cust, rel={"group": "G3b", "role": "month"},
       extra={**eb, "tax_ref": xb, "meter_date": D(2025, 9, 18), "debit_date": D(2025, 10, 10),
              "notes": [f"■ 前回ご請求分（2025年8月分）未納額：{G4B.RD.yen(ta)}円　／　今回ご請求金額：{G4B.RD.yen(tb)}円",
                        f"■ お支払いいただく合計額：{G4B.RD.yen(ta + tb)}円（2025年10月10日に合計額を口座振替いたします）"]},
       note="September invoice also shows the unpaid August amount and a combined total: billed_amount is September only")
    cust = CUSTOMERS[5]
    for m, prv, now, bd, s_, e_ in [(10, 22743, 22810, D(2025, 10, 14), D(2025, 9, 5), D(2025, 10, 6)),
                                    (11, 22801, 22850, D(2025, 11, 13), D(2025, 10, 7), D(2025, 11, 5))]:
        u = now - prv
        it, tot, tax = G4.water_items(u, 25)
        mk(f"G3c-{m}", "consecutive", "water", "w3", "water_notice", {"font": "M", "date": "reiwa", "month": "reiwa"}, VEC,
           [Rec("あさひ東第二店", "06-412-1185", None, bd, s_, e_, (2025, m), u, "m3", tot, it)], cust=cust,
           rel={"group": "G3c", "role": "meter_break"},
           extra={"tax_ref": tax, "tap_no": "AS-25-1185", "site_addr": "東和県あさひ市東町3-3", "meter_date": e_ + (D(2025, 1, 2) - D(2025, 1, 1)),
                  "meter_prev": prv, "meter_now": now},
           note="November previous reading 22,801 != October current reading 22,810 -> both needs_review")
    r = R_("G3d")
    cust = CUSTOMERS[1]
    ed = dict(plan="従量電灯C", capacity="8kVA", spid=G4.spid(r), site_addr="北陽県いずみ市本町3-8")
    ua, ub = 644, 702
    ia, ta, xa = G4.elec_lowv_incl(r, ua, kva=8)
    ib, _, _ = G4.elec_lowv_incl(r, ub, kva=8)
    ib.append(Item("前月分調整額（検針誤りによる精算）", -1240, rate="10月分 −40kWh"))
    tb, xb = retax(ib)
    mk("G3d-10", "consecutive", "electricity", "e3", "elec_notice", {"font": "M", "date": "reiwa", "month": "reiwa"}, VEC,
       [Rec("いずみ本町営業所", "0031477520", "HY-0072-480", D(2025, 10, 16), D(2025, 9, 9), D(2025, 10, 8), (2025, 10), ua, "kWh", ta, ia)],
       cust=cust, rel={"group": "G3d", "role": "month"},
       extra={**ed, "tax_ref": xa, "meter_date": D(2025, 10, 9), "debit_date": D(2025, 11, 5)})
    mk("G3d-11", "consecutive", "electricity", "e3", "elec_notice", {"font": "M", "date": "reiwa", "month": "reiwa"}, SCAN(),
       [Rec("いずみ本町営業所", "0031477520", "HY-0072-480", D(2025, 11, 17), D(2025, 10, 9), D(2025, 11, 7), (2025, 11), ub, "kWh", tb, ib)],
       cust=cust, rel={"group": "G3d", "role": "month"},
       extra={**ed, "tax_ref": xb, "meter_date": D(2025, 11, 8), "debit_date": D(2025, 12, 5),
              "notes": ["※ 前月分（2025年10月分）の検針誤りにより、40kWh分を精算し今回のご請求額から差し引いています。"]},
       note="an additive previous-month adjustment line (an item, rule 9.5) - not a duplicate or a conflict")

    # ---------- G4: summary vs individual invoices
    def summary_group(key, iss, cust, sites, indiv, mismatch=None, scan_indiv=()):
        """sites: (name, customer_no, contract, usage, kva/kw, power?, addr); indiv: names that get individual invoices;
        mismatch: {name: yen}: the summary prints the individual amount minus yen for that site."""
        r = R_(key)
        recs, indiv_docs = [], []
        bd, s_, e_, tm = D(2025, 11, 12), D(2025, 10, 1), D(2025, 10, 31), (2025, 10)
        for nm, cn, ctr, u, cap, power, addr in sites:
            it, tot, tax = (G4.elec_power_excl(r, u, cap) if power else G4.elec_lowv_incl(r, u, kva=cap))
            spid = G4.spid(r)
            plan = "低圧電力" if power else "従量電灯C"
            capt = f"{cap}{'kW' if power else 'kVA'}"
            amt = tot - (mismatch or {}).get(nm, 0)   # a stale amount printed on the summary for a mismatching site
            recs.append(Rec(nm, cn, ctr, bd, s_, e_, tm, u, "kWh", amt, extra={"spid": spid, "plan": plan, "capacity": capt}))
            if nm in indiv:
                indiv_docs.append((nm, Rec(nm, cn, ctr, bd, s_, e_, tm, u, "kWh", tot, it),
                                   {"plan": plan, "capacity": capt, "spid": spid, "site_addr": addr, "meter_date": D(2025, 11, 1),
                                    "debit_date": D(2025, 11, 28), **({"tax_ref": tax} if tax else {})}))
        mk(f"{key}-sum", "summary_individual", "electricity", iss, "dense_sites",
           {"landscape": True, "per_page": [len(recs)], "date": "kanji", "title": "電気料金ご請求書（総括）"}, VEC, recs, cust=cust,
           rel={"group": key, "role": "summary", "sites": [x[0] for x in sites], "mismatch": sorted(mismatch or {})},
           totals=[Total("合計", sum(x.usage_amount for x in recs), "kWh", sum(x.billed_amount for x in recs))],
           extra={"notes": ["※ 各拠点の個別のご請求書（明細）を別途お送りしています。お支払いは合計金額にて口座振替いたします。"]})
        for k, (nm, rec, ex) in enumerate(indiv_docs):
            mk(f"{key}-ind{k + 1}", "summary_individual", "electricity", iss, "elec_notice", {"font": "G", "date": "kanji"},
               SCAN() if nm in scan_indiv else VEC, [rec], cust=cust,
               rel={"group": key, "role": "individual", "site": nm, "mismatch": nm in (mismatch or {})}, extra=ex)

    S = lambda *a: a  # noqa: E731
    summary_group("G4a", "e4", CUSTOMERS[3],
                  [S("ひかり本社", "0004471100", "SD-118-4001", 1630, 15, False, "西海県ひかり市栄町1-1"),
                   S("ひかり第一工場", "0004471118", "SD-118-4002", 9820, 40, True, "西海県ひかり市新浜2-2"),
                   S("ひかり物流倉庫", "0004471126", "SD-118-4003", 2214, 15, True, "西海県ひかり市新浜4-8")],
                  indiv={"ひかり本社", "ひかり第一工場", "ひかり物流倉庫"}, scan_indiv={"ひかり第一工場"})
    summary_group("G4b", "e3", CUSTOMERS[4],
                  [S("いずみ本社", "0031600014", "HY-0081-001", 1312, 12, False, "北陽県いずみ市本町1-1"),
                   S("いずみ第二工場", "0031600022", "HY-0081-002", 12460, 49, True, "北陽県いずみ市工業団地9"),
                   S("いずみ研修所", "0031600030", "HY-0081-003", 488, 6, False, "北陽県いずみ市港町7-2")],
                  indiv={"いずみ本社", "いずみ第二工場"})
    summary_group("G4c", "e2", CUSTOMERS[0],
                  [S("あさひ東センター", "7700901148", "MS-0090114", 1977, 15, False, "東和県あさひ市東町9-1"),
                   S("あさひ西センター", "7700901156", "MS-0090115", 2406, 20, True, "東和県あさひ市西町2-5")],
                  indiv={"あさひ東センター", "あさひ西センター"}, mismatch={"あさひ西センター": 1980})

    # ---------- controls (no relation; one shares a site name with G3 but is another customer)
    r = R_("K1"); u = 29
    it, tot, tax = G4.water_items(u, 20)
    mk("K1", "standalone", "water", "w2", "water_table", {"font": "G", "date": "kanji"}, VEC,
       [Rec("緑町店", "0211-40-0071", None, D(2025, 8, 12), D(2025, 7, 5), D(2025, 8, 4), (2025, 8), u, "m3", tot, it)],
       extra={"tax_ref": tax}, note="same site name as G3a but another issuer / customer number: not the same claim")
    r = R_("K2")
    it, kg, tot, sub = G4.waste_lines(r, 2025, 10, 5, [("一般廃棄物（可燃）", 36), ("一般廃棄物（不燃）", 61)], with_vehicle=False)
    mk("K2", "standalone", "waste", "x2", "waste_manifest", {"font": "M", "date": "dot"}, SCAN(),
       [Rec("いずみ配送第二センター", "E-0093318", "EC-2024-207", D(2025, 11, 7), D(2025, 10, 1), D(2025, 10, 31), (2025, 10), kg, "kg", tot, it)],
       extra={"permit": "第0123045678号", "subtotal": sub})
    return out


# ====================================================================== rule §9 on the named documents
def resolve(ds: list[Doc], names: dict[str, str]) -> dict[str, dict]:
    """key -> {"status", "reasons" (accepted codes), "related" (expected file names), "keep" (record indices or None)}."""
    res = {d.key: {"status": d.status, "reasons": list(d.reasons), "related": [], "keep": None} for d in ds}
    groups: dict[str, list[Doc]] = {}
    for d in ds:
        g = d.extra["rel"]["group"]
        if g:
            groups.setdefault(g, []).append(d)
    for g, members in groups.items():
        roles = {d.extra["rel"]["role"] for d in members}
        if roles == {"superseded", "corrected"}:
            corr = [d for d in members if d.extra["rel"]["role"] == "corrected"]
            for d in members:
                if d.extra["rel"]["role"] == "superseded":
                    res[d.key].update(status="out_of_scope", reasons=["superseded"], related=[names[c.key] for c in corr])
        elif roles == {"dup"}:
            kept = min(members, key=lambda d: (d.extra["rel"]["marked"], d.render["mode"] != "vector", names[d.key]))
            for d in members:
                if d is not kept:
                    res[d.key].update(status="out_of_scope", reasons=["duplicate"], related=[names[kept.key]])
        elif roles == {"conflict"}:
            for d in members:
                res[d.key].update(status="needs_review", reasons=["conflicting_documents"],
                                  related=[names[o.key] for o in members if o is not d])
        elif roles == {"meter_break"}:
            for d in members:
                res[d.key].update(status="needs_review", reasons=["cross_document_inconsistency"],
                                  related=[names[o.key] for o in members if o is not d])
        elif roles <= {"summary", "individual"}:
            summ = next(d for d in members if d.extra["rel"]["role"] == "summary")
            ind = {d.extra["rel"]["site"]: d for d in members if d.extra["rel"]["role"] == "individual"}
            sites = summ.extra["rel"]["sites"]
            mism = [s for s in summ.extra["rel"]["mismatch"] if s in ind]
            keep = [i for i, s in enumerate(sites) if s not in ind]
            if mism:
                res[summ.key].update(status="needs_review", reasons=["cross_document_inconsistency"],
                                     related=[names[ind[s].key] for s in mism], keep=keep)
                for s in mism:
                    res[ind[s].key].update(status="needs_review", reasons=["cross_document_inconsistency"], related=[names[summ.key]])
            elif not keep:
                res[summ.key].update(status="out_of_scope", reasons=["covered_by_other_documents"],
                                     related=[names[d.key] for d in ind.values()], keep=[])
            else:
                res[summ.key].update(keep=keep)
        elif roles == {"month"} or roles == {"corrected"}:
            pass   # consistent consecutive months / a correction without its original: processed normally
        else:
            raise ValueError(f"{g}: unexpected roles {roles}")
    return res


def apply_resolution(t: dict, r: dict) -> None:
    exp = t["expected"]
    exp["status"], exp["accepted_review_reasons"], exp["related_files"] = r["status"], r["reasons"], r["related"]
    if exp["status"] == "out_of_scope":
        exp["records"] = []                       # not evaluated (rule 8.1)
    elif r["keep"] is not None:
        exp["records"] = [exp["records"][i] for i in r["keep"]]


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
    ds = docs(a.seed)
    names, used = {}, set()
    for d in ds:
        while True:
            n = f"{names_rng.getrandbits(40):010x}.pdf"
            if n not in used:
                used.add(n); names[d.key] = n
                break
    res = resolve(ds, names)
    truths, manifest, problems = [], [], []
    import fitz
    for d in ds:
        final = inp / names[d.key]
        vec, b, hidden = G4B.build(d, build_dir, final, random.Random(f"{a.seed}:render:{d.key}"))
        t = G4.truth_for(d, b, names[d.key])
        # Test 4 / 4b checks on the document itself (before rule §9 changes its status / records)
        errs = G4B.verify(d, b, vec, final, t)
        if any(c in CROSS_CODES for c in res[d.key]["reasons"]) and res[d.key]["status"] == "needs_review":
            errs = [e for e in errs if "needs_review without a reason" not in e]
        problems += errs
        apply_resolution(t, res[d.key])
        t["relation"] = {k: v for k, v in d.extra["rel"].items()}
        truths.append(t)
        with fitz.open(final) as doc:
            npages = doc.page_count
        manifest.append({"file_name": names[d.key], "doc_key": d.key, "category": d.category, "document_type": d.utility,
                         "render": d.render["mode"], "pages": npages, "sha256": hashlib.sha256(final.read_bytes()).hexdigest()})
        print(f"{d.key:12s} {d.category:20s} {d.render['mode']:6s} {res[d.key]['status']:12s} {res[d.key]['reasons']} -> {names[d.key]}",
              file=sys.stderr)
    problems += cross_checks(ds, truths, names)
    truths.sort(key=lambda t: t["file_name"])
    manifest.sort(key=lambda m: m["file_name"])
    (gt / "ground_truth.json").write_text(json.dumps({"seed": a.seed, "documents": truths}, ensure_ascii=False, indent=1))
    (gt / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1))
    (gt / "verification.json").write_text(json.dumps({"problems": problems}, ensure_ascii=False, indent=1))
    print(json.dumps({"documents": len(truths), "problems": problems}, ensure_ascii=False, indent=1))
    sys.exit(1 if problems else 0)


def cross_checks(ds, truths, names) -> list[str]:
    """The relations the rules rely on must hold in the printed values (not only in the generator's intent)."""
    errs = []
    by = {t["doc_key"]: t for t in truths}
    key = {d.key: d for d in ds}

    def rec0(k):
        return key[k].records[0]
    for g in ("G2a", "G2b", "G2c"):        # duplicates: identical printed values
        ms = [k for k in key if k.startswith(g)]
        vals = {(rec0(k).customer_number, rec0(k).target_month, rec0(k).billed_amount, rec0(k).usage_amount) for k in ms}
        if len(vals) != 1:
            errs.append(f"{g}: duplicates differ {vals}")
    a, b = rec0("G2d-a"), rec0("G2d-b")    # conflict: same claim, different values
    if (a.customer_number, a.target_month) != (b.customer_number, b.target_month) or a.billed_amount == b.billed_amount:
        errs.append("G2d: not a conflict")
    for g in ("G1a", "G1b"):               # correction: same claim, different amount, later billing date
        o, c = rec0(f"{g}-orig"), rec0(f"{g}-corr")
        if o.billed_amount == c.billed_amount or c.billing_date <= o.billing_date or o.target_month != c.target_month:
            errs.append(f"{g}: correction not distinguishable")
    for x, y, brk in (("G3a-07", "G3a-08", False), ("G3a-08", "G3a-09", False), ("G3c-10", "G3c-11", True)):
        cont = key[x].extra["meter_now"] == key[y].extra["meter_prev"]
        if cont == brk:
            errs.append(f"{x}/{y}: meter continuity {cont} but expected break={brk}")
    for d in ds:                           # meter readings vs printed usage on every water notice
        if "meter_now" in d.extra and d.records[0].usage_amount != d.extra["meter_now"] - d.extra["meter_prev"]:
            errs.append(f"{d.key}: usage != meter difference")
    for g in ("G4a", "G4b", "G4c"):        # summary rows vs individual invoices
        summ = key[f"{g}-sum"]
        for d in ds:
            if d.extra["rel"].get("group") == g and d.extra["rel"]["role"] == "individual":
                row = next(r for r in summ.records if r.site_name == d.extra["rel"]["site"])
                same = row.billed_amount == d.records[0].billed_amount and row.usage_amount == d.records[0].usage_amount
                if same == d.extra["rel"]["mismatch"]:
                    errs.append(f"{d.key}: summary agreement {same} contradicts mismatch flag")
    for t in truths:                       # relation reasons always name the related files, which exist
        e = t["expected"]
        if any(c in CROSS_CODES for c in e["accepted_review_reasons"]) and not e["related_files"]:
            errs.append(f"{t['doc_key']}: relation reason without related files")
        if not set(e["related_files"]) <= set(names.values()):
            errs.append(f"{t['doc_key']}: unknown related file")
    return errs


if __name__ == "__main__":
    main()
