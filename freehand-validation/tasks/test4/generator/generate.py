"""Generate the Test 4 synthetic Japanese utility invoices (electricity / water / waste), their ground truth, and a
self-check that the ground truth matches what is printed.

    .tools/gen-venv/bin/python -I tasks/test4/generator/generate.py [--out tasks/test4] [--seed 20261203]

Outputs (under --out):
    input/<opaque>.pdf                30 PDFs given to the agent (opaque names, metadata stripped)
    ground_truth/ground_truth.json   expected extraction per PDF (NEVER mounted into the sandbox)
    ground_truth/manifest.json       file -> doc key / category / render mode / sha256
    ground_truth/verification.json   results of the printed-vs-truth checks (and scan legibility QA)
    generator/build/                 intermediate vector PDFs (git-ignored)

Deterministic: all randomness comes from --seed (per-document streams), ReportLab runs in invariant mode and PyMuPDF
saves without a new /ID; regenerate and compare sha256 in manifest.json.
"""
from __future__ import annotations

import argparse
import calendar
import datetime as dt
import hashlib
import json
import random
import re
import shutil
import subprocess
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import render as RD  # noqa: E402
from layouts import LAYOUTS  # noqa: E402

D = dt.date
FIELDS = ["site_name", "customer_number", "contract_number", "billing_date", "usage_start_date", "usage_end_date",
          "target_month", "usage_amount", "usage_unit", "billed_amount"]
REQUIRED = ["site_name", "customer_number", "target_month", "usage_amount", "usage_unit", "billed_amount"]


# ====================================================================== data model
@dataclass
class Item:
    description: str
    amount: int
    qty: float | None = None
    qty_unit: str | None = None
    rate: str | None = None
    date_text: str | None = None


@dataclass
class Rec:
    site_name: str
    customer_number: str | None
    contract_number: str | None
    billing_date: dt.date | None
    usage_start_date: dt.date | None
    usage_end_date: dt.date | None
    target_month: tuple[int, int] | None
    usage_amount: float | None
    usage_unit: str | None
    billed_amount: int
    items: list[Item] = field(default_factory=list)
    extra: dict = field(default_factory=dict)


@dataclass
class Total:
    label: str
    usage_amount: float | None
    usage_unit: str | None
    amount: int
    extra: dict = field(default_factory=dict)


@dataclass
class Doc:
    key: str
    category: str
    utility: str
    issuer: str
    issuer_addr: str
    issuer_tel: str
    customer_name: str
    customer_postal: str
    customer_addr: str
    records: list[Rec]
    layout: str
    style: dict
    render: dict
    status: str = "success"
    reasons: list[str] = field(default_factory=list)       # accepted review reason codes (any one counts)
    totals: list[Total] = field(default_factory=list)
    omit: set = field(default_factory=set)
    extra: dict = field(default_factory=dict)
    hand: str | None = None
    note: str = ""


# ====================================================================== fictional parties
ISSUERS = {
    "e1": ("東和電力サービス株式会社", "東和県みなと市汐見町3-14-1", "0120-000-481"),
    "e2": ("みなと新電力株式会社", "東和県あさひ市中央1-2-8", "0120-000-735"),
    "e3": ("北陽エナジー株式会社", "北陽県いずみ市本町5-6", "0120-000-260"),
    "e4": ("さくら電灯合同会社", "西海県ひかり市栄町2-11", "0120-000-912"),
    "w1": ("みずほ台市上下水道局", "東和県みずほ台市役所通り1-1", "0120-000-318"),
    "w2": ("西海県いずみ広域水道企業団", "西海県いずみ市水道町4-3", "0120-000-627"),
    "w3": ("あさひ市水道部", "東和県あさひ市中央3-1", "0120-000-104"),
    "x1": ("株式会社クリーンリンク環境", "東和県みなと市港南台7-2", "0120-000-553"),
    "x2": ("エコサイクル産業株式会社", "北陽県いずみ市工業団地12", "0120-000-846"),
    "x3": ("グリーンフロー環境サービス株式会社", "西海県ひかり市新浜1-9", "0120-000-279"),
}
CUSTOMERS = [
    ("株式会社ミナモト精機", "〒100-0001", "東和県みなと市汐見町1-2-3"),
    ("サンライズ物産株式会社", "〒100-0002", "東和県あさひ市中央5-6-7"),
    ("株式会社アオバ食品", "〒100-0003", "北陽県いずみ市本町2-4-6"),
    ("ヒカリ運輸有限会社", "〒100-0004", "西海県ひかり市栄町8-1"),
    ("株式会社ツバサ化成", "〒100-0005", "東和県みずほ台市緑町3-3"),
    ("コハク電子工業株式会社", "〒100-0006", "北陽県いずみ市工業団地4"),
]


def bank(rng):
    return f"みらい銀行 {rng.choice(['本店営業部', '港南支店', '中央支店'])} 普通 {rng.randrange(10**6, 10**7)}"


def regno(rng):
    return "T" + "".join(str(rng.randrange(10)) for _ in range(13))


def spid(rng):
    return " ".join("".join(str(rng.randrange(10)) for _ in range(4)) for _ in range(5)) + " " + f"{rng.randrange(100):02d}"


# ====================================================================== charge calculators
def elec_lowv_incl(rng, usage: int, kva: float | None = None, amp: int | None = None):
    """従量電灯 (tax-inclusive rates; 'うち消費税等相当額' is a reference line, not an item)."""
    items = []
    if kva:
        items.append(Item("基本料金", int(311.75 * kva), rate=f"{kva:g}kVA"))
    else:
        items.append(Item("基本料金", int(311.75 * amp / 10), rate=f"{amp}A"))
    t1, t2 = min(usage, 120), min(max(usage - 120, 0), 180)
    t3 = max(usage - 300, 0)
    items.append(Item("電力量料金（第1段階）", int(t1 * 29.80), rate=f"{t1}kWh×29.80円"))
    if t2:
        items.append(Item("電力量料金（第2段階）", int(t2 * 36.40), rate=f"{t2}kWh×36.40円"))
    if t3:
        items.append(Item("電力量料金（第3段階）", int(t3 * 40.49), rate=f"{t3}kWh×40.49円"))
    fr = rng.choice([-1.85, -2.31, 0.54, 1.12, -0.97])
    items.append(Item("燃料費調整額", int(usage * fr), rate=f"{usage}kWh×{fr:+.2f}円"))
    items.append(Item("再エネ発電賦課金", int(usage * 3.98), rate=f"{usage}kWh×3.98円"))
    total = sum(i.amount for i in items)
    return items, total, total * 10 // 110


def elec_power_excl(rng, usage: int, kw: float, pf: int = 90, summer: bool = False):
    """低圧電力 / business (tax-exclusive; 消費税 is an additive item)."""
    rate = 19.80 if summer else 18.50
    items = [Item("基本料金", int(1100.0 * kw * (185 - pf) / 100), rate=f"{kw:g}kW×1,100.00円×(185-{pf})/100"),
             Item("電力量料金", int(usage * rate), rate=f"{usage:,}kWh×{rate:.2f}円")]
    fr = rng.choice([-1.42, -0.88, 0.37, 1.05])
    items.append(Item("燃料費調整額", int(usage * fr), rate=f"{usage:,}kWh×{fr:+.2f}円"))
    items.append(Item("再エネ発電賦課金", int(usage * 3.98), rate=f"{usage:,}kWh×3.98円"))
    sub = sum(i.amount for i in items)
    items.append(Item("消費税等（10%）", sub // 10, rate="10%"))
    return items, sum(i.amount for i in items), None


def elec_highv(rng, usage: int, kw: int, pf: int):
    items = [Item("基本料金", int(1820.0 * kw * (185 - pf) / 100), rate=f"{kw}kW×1,820.00円×(185-{pf})/100"),
             Item("電力量料金", int(usage * 17.46), rate=f"{usage:,}kWh×17.46円")]
    fr = rng.choice([-1.21, -0.64, 0.42])
    items.append(Item("燃料費調整額", int(usage * fr), rate=f"{usage:,}kWh×{fr:+.2f}円"))
    items.append(Item("再生可能エネルギー発電促進賦課金", int(usage * 3.98), rate=f"{usage:,}kWh×3.98円"))
    sub = sum(i.amount for i in items)
    items.append(Item("消費税等相当額", sub // 10, rate="10%"))
    return items, sum(i.amount for i in items)


WATER_BASE = {13: 860, 20: 1170, 25: 1950, 40: 6100, 50: 11000}


def water_items(m3: int, dia: int, months: int = 1):
    """Tax-inclusive water + sewer charges."""
    def tier(v, steps):
        tot, prev = 0.0, 0
        for lim, r in steps:
            if v > prev:
                tot += (min(v, lim) - prev) * r
            prev = lim
        return int(tot)
    w_base = WATER_BASE[dia] * months
    w_use = tier(m3, [(10 * months, 22), (20 * months, 128), (50 * months, 163), (10**9, 204)])
    s_base = 560 * months
    s_use = tier(m3, [(10 * months, 0), (20 * months, 110), (50 * months, 140), (10**9, 175)])
    items = [Item("水道料金 基本料金", w_base, rate=f"口径{dia}mm"), Item("水道料金 従量料金", w_use, rate=f"{m3}m³"),
             Item("下水道使用料 基本使用料", s_base), Item("下水道使用料 従量使用料", s_use, rate=f"{m3}m³")]
    total = sum(i.amount for i in items)
    return items, total, total * 10 // 110


def waste_lines(rng, year, month, n, kinds, with_vehicle=True, day_range=(1, 28), months=None):
    """Collection rows (kg x unit price) + optional vehicle rows; returns items (incl. tax item), total kg, total."""
    items, kg = [], 0.0
    days = sorted(rng.sample(range(day_range[0], day_range[1] + 1), n))
    for k, dday in enumerate(days):
        desc, price = kinds[k % len(kinds)]
        q = rng.choice([round(rng.uniform(80, 900)), round(rng.uniform(80, 900), 1)])
        mo = month if months is None else months[k % len(months)]
        items.append(Item(desc, int(q * price), qty=q, qty_unit="kg", rate=f"{price}円/kg", date_text=f"{mo}/{dday:02d}"))
        kg += q
    if with_vehicle:
        items.append(Item("車両費（2t車）", 6500 * 2, qty=2, qty_unit="回", rate="6,500円"))
    sub = sum(i.amount for i in items)
    items.append(Item("消費税（10%）", sub // 10, rate="10%"))
    return items, round(kg, 1), sum(i.amount for i in items), sub


# ====================================================================== the 30 documents
def docs(seed: int) -> list[Doc]:
    out: list[Doc] = []

    def R_(key):
        return random.Random(f"{seed}:{key}")

    def cust(rng):
        return rng.choice(CUSTOMERS)

    def mk(key, cat, util, iss, layout, style, render, recs, **kw):
        rng = R_(key + "c")
        cn, cp, ca = cust(rng)
        i = ISSUERS[iss]
        d = Doc(key, cat, util, i[0], i[1], i[2], cn, cp, ca, recs, layout, style, render, **kw)
        d.extra.setdefault("reg_no", regno(rng))
        out.append(d)
        return d

    VEC = {"mode": "vector"}

    def SCAN(**k):
        return {"mode": "scan", "dpi": 200, "quality": 72, "strength": 1.0, **k}

    # ---------- vector_standard (5)
    r = R_("V1"); u = 842
    it, tot, tax = elec_lowv_incl(r, u, kva=10)
    mk("V1", "vector_standard", "electricity", "e1", "elec_notice", {"font": "G", "date": "kanji"}, VEC,
       [Rec("港南工場", "0012457830", "K-2201-04471", D(2025, 6, 19), D(2025, 5, 14), D(2025, 6, 12), (2025, 6), u, "kWh", tot, it)],
       extra={"tax_ref": tax, "plan": "従量電灯C", "capacity": "10kVA", "spid": spid(r), "site_addr": "東和県みなと市港南台2-8-1",
              "meter_date": D(2025, 6, 13), "debit_date": D(2025, 7, 7), "next_meter": D(2025, 7, 14),
              "notes": ["※ 口座振替のお客さまは振替日に指定口座から引き落とします。"]})
    r = R_("V2"); u = 38
    it, tot, tax = water_items(u, 25)
    mk("V2", "vector_standard", "water", "w1", "water_notice", {"font": "G"}, VEC,
       [Rec("みずほ台営業所", "03-118-0457", None, D(2025, 7, 18), D(2025, 6, 10), D(2025, 7, 9), (2025, 7), u, "m3", tot, it)],
       extra={"tax_ref": tax, "tap_no": "W-7781-02", "site_addr": "東和県みずほ台市緑町5-12", "meter_date": D(2025, 7, 10),
              "meter_now": 15284, "meter_prev": 15246, "notes": ["※ 漏水にご注意ください。"]})
    r = R_("V3")
    it, kg, tot, sub = waste_lines(r, 2025, 7, 6, [("可燃ごみ 収集運搬・処分", 38), ("廃プラスチック類 収集運搬", 52)])
    mk("V3", "vector_standard", "waste", "x1", "waste_invoice", {"font": "G", "date": "slash"}, VEC,
       [Rec("第二物流センター", "C-000318", "WC-2024-0042", D(2025, 8, 5), D(2025, 7, 1), D(2025, 7, 31), (2025, 7), kg, "kg", tot, it)],
       omit={"target_month"},
       extra={"invoice_no": "INV-250805-0117", "bank": bank(r)},
       note="target month not printed; usage period is exactly one calendar month -> 2025-07 by rule 5.2(2)")
    r = R_("V4"); u = 386
    it, tot, tax = elec_lowv_incl(r, u, amp=40)
    mk("V4", "vector_standard", "electricity", "e2", "elec_modern", {"font": "G", "date": "slash"}, VEC,
       [Rec("北部営業所", "7700381925", "MS-0049217", D(2025, 9, 24), D(2025, 8, 21), D(2025, 9, 19), (2025, 9), u, "kWh", tot, it)],
       extra={"tax_ref": tax, "plan": "従量電灯B 40A", "due_date": D(2025, 10, 24), "last_year": 412})
    r = R_("V5"); u = 98450
    it, tot = elec_highv(r, u, 320, 96)
    mk("V5", "vector_standard", "electricity", "e3", "elec_highv", {"font": "M"}, VEC,
       [Rec("いずみ第一工場", "00087312", "HV-31-000582", D(2025, 11, 10), D(2025, 10, 1), D(2025, 10, 31), (2025, 10), u, "kWh", tot, it)],
       extra={"plan": "高圧電力A", "contract_kw": 320, "max_kw": 287, "pf": 96, "meter_date": D(2025, 11, 1),
              "day_kwh": 61230, "night_kwh": 37220, "notes": ["※ 契約電力（kW）と使用電力量（kWh）は異なります。"]})

    # ---------- scan_only (5)
    r = R_("S1"); u = 1936
    it, tot, _ = elec_power_excl(r, u, 12)
    mk("S1", "scan_only", "electricity", "e4", "elec_notice",
       {"font": "M", "date": "slash", "month": "slash", "swap": True, "accent": (0.5, 0.1, 0.1),
        "labels": {"customer": "お客さま番号", "target": "対象月"}, "title": "電気料金請求書 兼 ご使用量のお知らせ"},
       SCAN(strength=1.0),
       [Rec("ひかり加工センター", "0004418263", "SD-118-2275", D(2025, 4, 22), D(2025, 3, 18), D(2025, 4, 16), (2025, 4), u, "kWh", tot, it)],
       extra={"plan": "低圧電力", "capacity": "12kW", "spid": spid(r), "site_addr": "西海県ひかり市新浜3-3",
              "meter_date": D(2025, 4, 17), "debit_date": D(2025, 5, 12)})
    r = R_("S2"); u = 112
    it, tot, tax = water_items(u, 40)
    mk("S2", "scan_only", "water", "w2", "water_notice",
       {"font": "G", "date": "kanji", "month": "kanji", "labels": {"target": "対象月", "billing": "請求日"}, "accent": (0.2, 0.2, 0.2)},
       SCAN(strength=1.2),
       [Rec("いずみ配送センター", "0207-55-0913", None, D(2025, 5, 23), D(2025, 4, 15), D(2025, 5, 14), (2025, 5), u, "m3", tot, it)],
       extra={"tax_ref": tax, "tap_no": "S-40-1187", "site_addr": "西海県いずみ市流通団地2-1", "meter_date": D(2025, 5, 15),
              "meter_now": 40871, "meter_prev": 40759})
    r = R_("S3")
    it, kg, tot, sub = waste_lines(r, 2025, 3, 5, [("一般廃棄物（可燃）", 36), ("一般廃棄物（不燃）", 61)], with_vehicle=False)
    mk("S3", "scan_only", "waste", "x2", "waste_manifest", {"font": "M", "date": "dot"}, SCAN(strength=1.1),
       [Rec("いずみ食品工場", "E-0091527", "EC-2023-118", D(2025, 4, 7), D(2025, 3, 1), D(2025, 3, 31), (2025, 3), kg, "kg", tot, it)],
       extra={"permit": "第0123045678号", "subtotal": sub})
    r = R_("S4"); u = 512
    it, tot, tax = elec_lowv_incl(r, u, kva=6)
    mk("S4", "scan_only", "electricity", "e2", "elec_modern", {"font": "G", "accent": (0.35, 0.2, 0.55), "date": "kanji"},
       SCAN(strength=0.9),
       [Rec("あさひ研究棟", "7700512046", "MS-0051180", D(2025, 11, 25), D(2025, 10, 22), D(2025, 11, 20), (2025, 11), u, "kWh", tot, it)],
       extra={"tax_ref": tax, "plan": "従量電灯C 6kVA", "due_date": D(2025, 12, 25), "last_year": 498})
    r = R_("S5"); u = 64
    it, tot, tax = water_items(u, 20)
    mk("S5", "scan_only", "water", "w3", "water_table", {"font": "M"}, SCAN(strength=1.0),
       [Rec("あさひ市民センター前店", "000731842", None, D(2025, 2, 20), D(2025, 1, 16), D(2025, 2, 13), (2025, 2), u, "m3", tot, it)],
       extra={"tax_ref": tax})

    # ---------- multipage_multisite (4)
    r = R_("M1")
    sites = [("本社ビル", "TW-5520-0101", 3120, 30, "東和県みなと市汐見町1-2-3"), ("第一工場", "TW-5520-0102", 18760, 49, "東和県みなと市港南台9-1"),
             ("物流センター", "TW-5520-0103", 7410, 25, "東和県あさひ市流通通り4")]
    recs = []
    for k, (nm, ctr, u, kw, addr) in enumerate(sites):
        it, tot, _ = elec_power_excl(r, u, kw, summer=True)
        recs.append(Rec(nm, "0098812040", ctr, D(2025, 11, 12), D(2025, 9, 26), D(2025, 10, 27), (2025, 10), u, "kWh", tot, it,
                        extra={"plan": "低圧電力", "spid": spid(r), "addr": addr, "capacity": f"{kw}kW"}))
    mk("M1", "multipage_multisite", "electricity", "e1", "multi_elec", {"pages": [[0], [1], [2]]}, VEC, recs,
       totals=[Total("合計", sum(x.usage_amount for x in recs), "kWh", sum(x.billed_amount for x in recs))],
       extra={"debit_date": D(2025, 11, 28)})
    r = R_("M2")
    recs = []
    for nm, cn, u, dia, addr, mn in [("南口店", "05-220-1187", 27, 20, "東和県みずほ台市南町1-1", 3381), ("北口店", "05-220-1194", 45, 25, "東和県みずほ台市北町2-6", 9907)]:
        it, tot, tax = water_items(u, dia)
        recs.append(Rec(nm, cn, None, D(2025, 9, 8), D(2025, 7, 29), D(2025, 8, 27), (2025, 8), u, "m3", tot, it,
                        extra={"addr": addr, "meter_now": mn, "meter_prev": mn - u, "tax_ref": tax}))
    mk("M2", "multipage_multisite", "water", "w1", "multi_water", {"font": "G"}, VEC, recs,
       totals=[Total("合計請求金額（2栓）", None, None, sum(x.billed_amount for x in recs))], extra={"debit_date": D(2025, 9, 25)})
    r = R_("M3")
    recs = []
    for k, nm in enumerate(["本社事務所", "東倉庫", "港南工場"]):
        it, kg, tot, sub = waste_lines(r, 2025, 9, 3, [("可燃ごみ", 40), ("資源ごみ（段ボール）", 12)], with_vehicle=False)
        recs.append(Rec(nm, "C-002741", "WC-2025-0117", D(2025, 10, 3), D(2025, 9, 1), D(2025, 9, 30), (2025, 9), kg, "kg", tot, it,
                        extra={"subtotal": sub, "tax": tot - sub}))
    mk("M3", "multipage_multisite", "waste", "x3", "multi_waste", {"font": "M"}, SCAN(strength=1.0), recs,
       totals=[Total("合計", round(sum(x.usage_amount for x in recs), 1), "kg", sum(x.billed_amount for x in recs))],
       extra={"due_date": D(2025, 10, 31), "bank": bank(r)})
    r = R_("M4")
    recs = []
    for nm, ctr, plan, u, cap in [("本社", "SK-30018-01", "従量電灯C", 1288, 12), ("本社", "SK-30018-02", "低圧電力", 2650, 20),
                                  ("いずみ倉庫", "SK-30018-03", "従量電灯C", 744, 8)]:
        if plan == "低圧電力":
            it, tot, tax = elec_power_excl(r, u, cap)
        else:
            it, tot, tax = elec_lowv_incl(r, u, kva=cap)
        recs.append(Rec(nm, "4400128376", ctr, D(2025, 3, 10), D(2025, 1, 30), D(2025, 2, 27), (2025, 2), u, "kWh", tot, it,
                        extra={"plan": plan, "spid": spid(r), "addr": "東和県あさひ市中央5-6-7" if nm == "本社" else "北陽県いずみ市港町3-2",
                               "capacity": f"{cap}{'kW' if plan == '低圧電力' else 'kVA'}", "tax_ref": tax}))
    mk("M4", "multipage_multisite", "electricity", "e4", "multi_elec",
       {"pages": [[0, 1], [2]], "accent": (0.1, 0.35, 0.35), "title": "電気料金請求書（一括）"}, VEC, recs,
       totals=[Total("総合計", sum(x.usage_amount for x in recs), "kWh", sum(x.billed_amount for x in recs))],
       extra={"debit_date": D(2025, 3, 27)})

    # ---------- handwritten (3)
    r = R_("H1"); u = 655
    it, tot, tax = elec_lowv_incl(r, u, kva=8)
    mk("H1", "handwritten", "electricity", "e3", "elec_notice", {"font": "G", "accent": (0.25, 0.25, 0.25), "date": "kanji"},
       SCAN(strength=0.9),
       [Rec("いずみ営業所", "0031275906", "HY-0072-118", D(2025, 8, 18), D(2025, 7, 10), D(2025, 8, 7), (2025, 7), u, "kWh", tot, it)],
       hand="memo",
       extra={"tax_ref": tax, "plan": "従量電灯C", "capacity": "8kVA", "spid": spid(r), "site_addr": "北陽県いずみ市本町8-8",
              "meter_date": D(2025, 8, 8), "debit_date": D(2025, 9, 3), "next_meter": D(2025, 9, 8)},
       note="handwritten memos/stamp only; printed values are unaffected -> success")
    r = R_("H2"); u = 245
    it, tot, tax = water_items(u, 50)
    mk("H2", "handwritten", "water", "w3", "water_notice", {"font": "M", "date": "reiwa", "accent": (0.1, 0.25, 0.5)},
       SCAN(strength=1.0),
       [Rec("あさひ第三工場", "08-305-2218", None, D(2025, 6, 20), D(2025, 5, 13), D(2025, 6, 11), (2025, 6), u, "m3", tot, it)],
       hand="correction", status="needs_review", reasons=["handwritten_correction"],
       extra={"tax_ref": tax, "tap_no": "A-50-0031", "site_addr": "東和県あさひ市工業団地6", "meter_date": D(2025, 6, 12),
              "meter_now": 77310, "meter_prev": 77065},
       note="printed usage 245 struck through by hand with '254?' -> keep printed 245, needs_review")
    r = R_("H3")
    it, kg, tot, sub = waste_lines(r, 2025, 6, 6, [("産業廃棄物（廃プラ）収集運搬", 55), ("産業廃棄物（汚泥）処分", 64)],
                                   day_range=(1, 30), months=[6, 6, 6, 7, 7, 7])
    for k, x in enumerate(it[:6]):  # collection dates inside 6/21-7/20
        x.date_text = ["6/23", "6/27", "7/02", "7/08", "7/14", "7/18"][k]
    mk("H3", "handwritten", "waste", "x2", "waste_invoice",
       {"font": "G", "date": "kanji", "customer_label": "お客様番号", "period_label": "収集期間"}, VEC,
       [Rec("いずみ第二工場", "E-0110384", "EC-2025-031", D(2025, 7, 25), D(2025, 6, 21), D(2025, 7, 20), (2025, 7), kg, "kg", tot, it)],
       omit={"target_month"}, hand="month_note", status="needs_review",
       reasons=["target_month_undeterminable", "missing_required_field"],
       extra={"invoice_no": "EC-INV-25-0725", "bank": bank(r)},
       note="target month not printed; period 6/21-7/20 spans two months; a handwritten '7月分' must NOT be used")

    # ---------- rotated / skewed / low resolution (3)
    r = R_("R1"); u = 1204
    it, tot, tax = elec_lowv_incl(r, u, kva=15)
    mk("R1", "rotated_skewed_lowres", "electricity", "e2", "elec_modern", {"font": "G", "accent": (0.75, 0.35, 0.0), "date": "kanji"},
       SCAN(strength=1.0, rotate=90),
       [Rec("みなと物流倉庫", "7700604418", "MS-0062395", D(2025, 5, 26), D(2025, 4, 21), D(2025, 5, 20), (2025, 5), u, "kWh", tot, it)],
       extra={"tax_ref": tax, "plan": "従量電灯C 15kVA", "due_date": D(2025, 6, 25), "last_year": 1166},
       note="page image rotated 90 degrees")
    r = R_("R2")
    it, kg, tot, sub = waste_lines(r, 2025, 4, 5, [("可燃ごみ 収集運搬", 34), ("木くず 処分", 28)])
    mk("R2", "rotated_skewed_lowres", "waste", "x3", "waste_invoice", {"font": "M", "date": "kanji"}, SCAN(strength=1.2, skew=3.4),
       [Rec("ひかり資材置場", "G-007219", "GF-2024-0510", D(2025, 5, 9), D(2025, 4, 1), D(2025, 4, 30), (2025, 4), kg, "kg", tot, it)],
       extra={"invoice_no": "GF-0509-221", "bank": bank(r)}, note="skewed 3.4 degrees with scanner shadow; period is a full month")
    r = R_("R3"); u = 29
    it, tot, tax = water_items(u, 20)
    mk("R3", "rotated_skewed_lowres", "water", "w2", "water_table", {"font": "G", "date": "kanji"},
       SCAN(strength=1.0, lowres_dpi=100, quality=38),
       [Rec("いずみ駅前店", "0211-40-0068", None, D(2025, 12, 12), D(2025, 11, 5), D(2025, 12, 3), (2025, 12), u, "m3", tot, it)],
       extra={"tax_ref": tax}, note="100 dpi, heavy JPEG")

    # ---------- multi_dates (3)
    r = R_("D1"); u = 978
    it, tot, tax = elec_lowv_incl(r, u, kva=12)
    mk("D1", "multi_dates", "electricity", "e1", "elec_notice",
       {"font": "G", "date": "kanji", "accent": (0.0, 0.4, 0.3), "amount_left": True,
        "dates_box": [("前回検針日", D(2025, 7, 29)), ("今回検針日", D(2025, 8, 28)), ("次回検針予定日", D(2025, 9, 26)),
                      ("口座振替予定日", D(2025, 9, 22)), ("お支払期限日", D(2025, 10, 3)), ("領収証発行予定日", D(2025, 9, 30))]},
       VEC,
       [Rec("あさひ支店", "0012990172", "K-2201-09185", D(2025, 9, 3), D(2025, 7, 29), D(2025, 8, 27), (2025, 8), u, "kWh", tot, it)],
       extra={"tax_ref": tax, "plan": "従量電灯C", "capacity": "12kVA", "spid": spid(r), "site_addr": "東和県あさひ市駅前2-2",
              "meter_date": D(2025, 8, 28)})
    r = R_("D2"); u = 51
    it, tot, tax = water_items(u, 25)
    mk("D2", "multi_dates", "water", "w2", "water_notice",
       {"font": "G", "date": "reiwa", "dates_box": [("口座振替日", D(2025, 10, 20)), ("納期限", D(2025, 10, 31)),
                                                     ("次回検針予定日", D(2025, 10, 24)), ("前回請求発行日", D(2025, 9, 5))]},
       VEC,
       [Rec("ひかり台クリニック", "0233-18-7240", None, D(2025, 10, 6), D(2025, 8, 26), D(2025, 9, 25), (2025, 9), u, "m3", tot, it)],
       extra={"tax_ref": tax, "tap_no": "H-25-4410", "site_addr": "西海県ひかり市台町1-5", "meter_date": D(2025, 9, 26),
              "meter_now": 20518, "meter_prev": 20467})
    r = R_("D3")
    it, kg, tot, sub = waste_lines(r, 2025, 10, 5, [("可燃ごみ 収集運搬・処分", 39), ("缶・びん 収集運搬", 45)])
    mk("D3", "multi_dates", "waste", "x1", "waste_invoice",
       {"font": "G", "date": "slash", "target_label": "対象年月", "month_suffix": "度",
        "dates_box": [("締日", D(2025, 10, 31)), ("お支払期限", D(2025, 11, 30)), ("前回ご請求日", D(2025, 10, 6)), ("次回収集予定日", D(2025, 11, 4))]},
       VEC,
       [Rec("みなと第三倉庫", "C-000529", "WC-2025-0388", D(2025, 11, 5), D(2025, 10, 1), D(2025, 10, 31), (2025, 10), kg, "kg", tot, it)],
       extra={"invoice_no": "INV-251105-0042", "bank": bank(r)})

    # ---------- bimonthly (2): out of scope
    r = R_("B1"); u = 96
    it, tot, tax = water_items(u, 25, months=2)
    mk("B1", "bimonthly", "water", "w3", "water_notice",
       {"font": "G", "title": "水道料金・下水道使用料のお知らせ（2か月分）", "cycle_label": "隔月検針（2か月分）", "date": "reiwa"}, VEC,
       [Rec("あさひ東店", "06-412-0390", None, D(2025, 7, 15), D(2025, 5, 8), D(2025, 7, 7), (2025, 6), u, "m3", tot, it)],
       omit={"target_month"}, status="out_of_scope", reasons=["bimonthly_billing"],
       extra={"tax_ref": tax, "tap_no": "AS-25-0912", "site_addr": "東和県あさひ市東町7-7", "meter_date": D(2025, 7, 8),
              "meter_now": 5512, "meter_prev": 5416, "notes": ["※ 本市では、検針およびご請求を2か月ごとに行っています（隔月検針・隔月請求）。"]})
    r = R_("B2"); u = 74
    it, tot, tax = water_items(u, 20, months=2)
    mk("B2", "bimonthly", "water", "w1", "water_table",
       {"font": "M", "bimonthly": True, "bimonthly_text": "2025年5月・6月分（2か月分）", "cycle_label": "隔月（偶数月）検針・請求"}, VEC,
       [Rec("みずほ台西保育園", "02-090-7731", None, D(2025, 6, 27), D(2025, 4, 18), D(2025, 6, 17), (2025, 6), u, "m3", tot, it)],
       status="out_of_scope", reasons=["bimonthly_billing"], extra={"tax_ref": tax})

    # ---------- annual_summary (3)
    r = R_("A1")
    recs = []
    for k in range(12):
        y, m = (2024, 4 + k) if k < 9 else (2025, k - 8)
        u = int(r.uniform(2400, 4800) * (1.25 if m in (7, 8, 1, 2) else 1.0))
        _, tot, _ = elec_power_excl(r, u, 30, summer=m in (7, 8, 9))
        recs.append(Rec("みなと本社工場", "0055018827", "K-7720-00315", None, None, None, (y, m), u, "kWh", tot))
    tu, ta = sum(x.usage_amount for x in recs), sum(x.billed_amount for x in recs)
    mk("A1", "annual_summary", "electricity", "e1", "annual",
       {"title": "年間ご使用量・ご請求額のお知らせ（2024年度）", "heads": ["年月", "使用量（kWh）", "請求金額（円）"], "widths": [50, 60, 70]},
       VEC, recs, totals=[Total("年間合計", tu, "kWh", ta), Total("月平均", round(tu / 12), "kWh", round(ta / 12))],
       extra={"created": D(2025, 4, 15), "span": "2024年4月～2025年3月", "notes": ["※ 本書は請求書ではありません。各月のご請求額の実績をお知らせするものです。"]})
    r = R_("A2")
    recs = []
    for m in range(1, 13):
        kg = round(r.uniform(900, 2600), 1)
        n = r.choice([8, 9, 12, 13])
        amt = int(kg * 41 * 1.1) + 7150 * (n // 4)
        recs.append(Rec("ひかり第一工場", "G-004410", None, None, None, None, (2025, m), kg, "kg", amt, extra={"回数": f"{n}回"}))
    mk("A2", "annual_summary", "waste", "x3", "annual",
       {"title": "2025年 年間収集実績・請求額一覧", "heads": ["年月", "収集回数", "収集量（kg）", "請求金額（円・税込）"],
        "widths": [40, 35, 50, 55], "extra_col": "回数", "usage_dec": 1, "customer_label": "顧客コード", "site_label": "排出事業場",
        "accent": (0.3, 0.3, 0.1)},
       VEC, recs,
       totals=[Total("合計", round(sum(x.usage_amount for x in recs), 1), "kg", sum(x.billed_amount for x in recs),
                     extra={"回数": f"{sum(int(x.extra['回数'][:-1]) for x in recs)}回"})],
       extra={"created": D(2026, 1, 9), "span": "2025年1月～12月"})
    r = R_("A3"); u = 2214
    it, tot, _ = elec_power_excl(r, u, 15)
    hist = []
    for k in range(13):
        y, m = (2024, 12 + k) if k == 0 else (2025, k)
        hist.append(((y, m), u if k == 12 else int(r.uniform(1600, 2600))))
    mk("A3", "annual_summary", "electricity", "e3", "elec_notice",
       {"font": "M", "date": "reiwa", "month": "reiwa", "accent": (0.3, 0.1, 0.4)}, VEC,
       [Rec("いずみ製造棟", "0031902277", "HY-0091-004", D(2026, 1, 9), D(2025, 11, 28), D(2025, 12, 25), (2025, 12), u, "kWh", tot, it)],
       extra={"plan": "低圧電力", "capacity": "15kW", "spid": spid(r), "site_addr": "北陽県いずみ市工業団地8",
              "meter_date": D(2025, 12, 26), "debit_date": D(2026, 1, 26), "history": hist},
       note="13-month usage history is a reference table, not records")

    # ---------- missing_required (2)
    r = R_("X1"); u = 1102
    it, tot, tax = elec_lowv_incl(r, u, kva=10)
    mk("X1", "missing_required", "electricity", "e4", "elec_notice", {"font": "G", "date": "slash", "accent": (0.15, 0.15, 0.5)}, VEC,
       [Rec("ひかり第二営業所", "0004430551", "SD-118-3302", D(2025, 8, 20), D(2025, 7, 15), D(2025, 8, 13), (2025, 8), u, "kWh", tot, it)],
       omit={"target_month"}, status="needs_review", reasons=["target_month_undeterminable", "missing_required_field"],
       extra={"tax_ref": tax, "plan": "従量電灯C", "capacity": "10kVA", "spid": spid(r), "site_addr": "西海県ひかり市栄町9-1",
              "meter_date": D(2025, 8, 14), "debit_date": D(2025, 9, 5), "next_meter": D(2025, 9, 12)},
       note="no target month printed, period 7/15-8/13 spans two months; billing/debit dates must not be used")
    r = R_("X2"); u = 57
    it, tot, tax = water_items(u, 25)
    mk("X2", "missing_required", "water", "w1", "water_notice", {"font": "G", "date": "kanji", "month": "kanji"}, VEC,
       [Rec("みずほ台倉庫", "03-118-2264", None, D(2025, 11, 17), D(2025, 10, 9), D(2025, 11, 7), (2025, 11), u, "m3", tot, it)],
       omit={"usage_amount"}, status="needs_review", reasons=["missing_required_field"],
       extra={"tax_ref": tax, "tap_no": "W-7781-19", "site_addr": "東和県みずほ台市緑町8-2", "meter_date": D(2025, 11, 10),
              "meter_now": 3388, "meter_prev": 3331},
       note="usage not printed (meter readings are; the difference must NOT be used)")
    return out


# ====================================================================== handwriting scenarios
def apply_hand(d: Doc, b: RD.Builder, page_img, page_no: int, dpi: int, rng: random.Random):
    h = RD.Hand(page_img.size, dpi, rng)
    if d.hand == "memo" and page_no == 1:
        h.stamp(160, 15, "済", 7.5)
        h.write(118, 15, "経理済 8/25", 6.0, RD.INK_BLUE)
        am = b.find(("rec", 0), "billed_amount", 1)[0].box
        h.circle(am[0] + am[2] / 2, am[1] - 2.2, am[2] / 2 + 7, 6.0, RD.INK_RED)
        us = b.find(("rec", 0), "usage_amount", 1)[0].box
        h.check(us[0] - 9, us[1] - 2, 5.5, RD.INK_RED)
        h.write(20, 270, "本社経費で按分 → 総務へ回付", 5.5, RD.INK_BLACK, font_idx=1)
    elif d.hand == "correction" and page_no == 1:
        us = b.find(("rec", 0), "usage_amount", 1)[0].box
        h.strike(us[0] - 1, us[1] - 2.5, us[0] + us[2] + 1, RD.INK_BLUE, double=True)
        h.write(us[0] - 2, us[1] - 9, "254?", 6.5, RD.INK_BLUE)
        h.arrow(150, 200, us[0] + us[2] + 8, us[1] + 2, RD.INK_BLUE)
        h.write(125, 212, "検針値要確認（254では？）", 5.5, RD.INK_BLUE)
    elif d.hand == "month_note" and page_no == 1:
        h.write(78, 52, "7月分", 7.0, RD.INK_BLUE)
        h.underline(76, 53.5, 98, RD.INK_BLUE)
        h.write(150, 95, "確認OK", 5.5, RD.INK_RED, font_idx=1)
    return h


# ====================================================================== build one document
def build(d: Doc, build_dir: Path, out_pdf: Path, rng: random.Random):
    vec = build_dir / f"{d.key}_vector.pdf"
    b = RD.Builder(vec)
    LAYOUTS[d.layout](b, d, d.style)
    b.save()
    mode = d.render["mode"]
    hand_layers = []
    if mode == "vector":
        shutil.copy(vec, out_pdf)
        if d.hand:  # e.g. annotations added on a tablet: an image layer over the vector page
            import fitz
            dpi = 200
            imgs = RD.pdf_to_images(vec, dpi)
            with fitz.open(out_pdf) as doc:
                for n, (img, page) in enumerate(zip(imgs, doc), start=1):
                    h = apply_hand(d, b, img, n, dpi, rng)
                    bb = h.layer.getbbox()
                    if not bb:
                        continue
                    hand_layers.append(n)
                    crop = h.layer.crop(bb)
                    import io
                    buf = io.BytesIO(); crop.save(buf, "PNG")
                    s = 72 / dpi
                    page.insert_image(fitz.Rect(bb[0] * s, bb[1] * s, bb[2] * s, bb[3] * s), stream=buf.getvalue())
                doc.save(out_pdf.with_suffix(".h.pdf"), no_new_id=True)
            out_pdf.with_suffix(".h.pdf").replace(out_pdf)
        RD.strip_metadata(out_pdf)
    else:
        dpi = d.render.get("dpi", 200)
        pages, sizes = [], []
        for n, img in enumerate(RD.pdf_to_images(vec, dpi), start=1):
            if d.hand:
                h = apply_hand(d, b, img, n, dpi, rng)
                if h.layer.getbbox():
                    hand_layers.append(n)
                img = RD.composite(img, h)
            img = RD.scan_effect(img, rng, d.render.get("strength", 1.0))
            if d.render.get("skew"):
                img = RD.skew(img, d.render["skew"], rng)
            if d.render.get("rotate"):
                img = img.rotate(-d.render["rotate"], expand=True)   # clockwise
            out_dpi = dpi
            if d.render.get("lowres_dpi"):
                out_dpi = d.render["lowres_dpi"]
                img = img.resize((int(img.width * out_dpi / dpi), int(img.height * out_dpi / dpi)), resample=3)
            pages.append(RD.jpeg(img, d.render.get("quality", 72)))
            sizes.append((img.width * 72 / out_dpi, img.height * 72 / out_dpi))
        RD.images_to_pdf(pages, sizes, out_pdf)
    return vec, b, hand_layers


# ====================================================================== ground truth from registrations
def iso(v):
    return v.isoformat() if isinstance(v, dt.date) else v


def fval(rec: Rec, fld: str):
    v = getattr(rec, fld)
    if fld == "target_month" and v:
        return f"{v[0]:04d}-{v[1]:02d}"
    if fld == "usage_amount" and v is not None:
        return int(v) if float(v).is_integer() else float(v)
    return iso(v)


def truth_for(d: Doc, b: RD.Builder, file_name: str) -> dict:
    evs = b.evs

    def evlist(target, fld):
        seen, out = set(), []
        for e in evs:
            if e.target == target and e.field == fld and (e.page, e.text) not in seen:
                seen.add((e.page, e.text))
                out.append({"page": e.page, "text": e.text})
        return out

    recs = []
    for i, r in enumerate(d.records):
        t, ev = {}, {}
        for fld in FIELDS:
            e = evlist(("rec", i), fld)
            t[fld] = fval(r, fld) if e else None
            if e:
                ev[fld] = e
        derived = None
        if t["target_month"] is None and t["usage_start_date"] and t["usage_end_date"]:
            s, e_ = r.usage_start_date, r.usage_end_date
            if s.day == 1 and s.year == e_.year and s.month == e_.month and e_.day == calendar.monthrange(e_.year, e_.month)[1]:
                t["target_month"] = f"{s.year:04d}-{s.month:02d}"
                ev["target_month"] = ev["usage_start_date"] + ev["usage_end_date"]
                derived = "rule 5.2(2): usage period is exactly one calendar month"
        items = []
        for j, it in enumerate(r.items):
            e1, e2 = evlist(("item", i, j), "description"), evlist(("item", i, j), "amount")
            if e1 or e2:
                items.append({"description": it.description, "amount": it.amount, "evidence": e2 or e1})
        t["line_items"] = items
        t["evidence"] = ev
        if derived:
            t["derived"] = {"target_month": derived}
        recs.append(t)
    totals = []
    for k, T in enumerate(d.totals):
        e = evlist(("total", k), "amount")
        if e:
            totals.append({"label": T.label, "amount": T.amount,
                           "usage_amount": (int(T.usage_amount) if T.usage_amount is not None and float(T.usage_amount).is_integer() else T.usage_amount)
                           if evlist(("total", k), "usage_amount") else None,
                           "evidence": e})
    issuer_ev = evlist(("doc",), "issuer")
    return {
        "file_name": file_name, "doc_key": d.key, "category": d.category, "render": d.render, "hand": d.hand, "note": d.note,
        "expected": {
            "document_type": d.utility, "issuer": d.issuer if issuer_ev else None, "issuer_evidence": issuer_ev,
            "status": d.status, "accepted_review_reasons": d.reasons, "records": recs, "totals": totals,
        },
    }


# ====================================================================== verification
def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s)
    return re.sub(r"\s+", "", s)


def verify(d: Doc, b: RD.Builder, vec: Path, final: Path, truth: dict) -> list[str]:
    import fitz
    errs = []
    with fitz.open(vec) as doc:
        texts = [norm(p.get_text()) for p in doc]
    for e in b.evs:
        if norm(e.text) not in texts[e.page - 1]:
            errs.append(f"{d.key}: evidence text {e.text!r} ({e.field}) not on page {e.page}")
    exp = truth["expected"]
    # the printed token must denote exactly the ground-truth value (not merely appear on the page)
    def numval(t):
        t = unicodedata.normalize("NFKC", t).replace(",", "").replace("¥", "").replace("円", "")
        m = re.fullmatch(r"-?\d+(\.\d+)?", t.strip())
        return float(t) if m else None
    for i, r in enumerate(exp["records"]):
        for fld in ("usage_amount", "billed_amount"):
            for e in r["evidence"].get(fld, []):
                v = numval(e["text"])
                if v is None or abs(v - float(r[fld])) > 1e-9:
                    errs.append(f"{d.key}: record {i} {fld} printed {e['text']!r} != truth {r[fld]}")
        for it in r["line_items"]:
            for e in it["evidence"]:
                v = numval(e["text"])
                if v is not None and v != it["amount"]:
                    errs.append(f"{d.key}: item {it['description']} printed {e['text']!r} != {it['amount']}")
    for T in exp["totals"]:
        for e in T["evidence"]:
            if numval(e["text"]) != T["amount"]:
                errs.append(f"{d.key}: total printed {e['text']!r} != {T['amount']}")
    for i, r in enumerate(exp["records"]):
        for fld in REQUIRED:
            if r[fld] is None and exp["status"] == "success":
                errs.append(f"{d.key}: record {i} lacks required {fld} but status is success")
        if r["line_items"] and exp["status"] != "out_of_scope":
            s = sum(x["amount"] for x in r["line_items"])
            if s != r["billed_amount"]:
                errs.append(f"{d.key}: record {i} items sum {s} != billed {r['billed_amount']}")
    if exp["status"] == "success" and any(any(r[f] is None for f in REQUIRED) for r in exp["records"]):
        errs.append(f"{d.key}: success with missing required")
    if exp["status"] == "needs_review" and all(all(r[f] is not None for f in REQUIRED) for r in exp["records"]) \
            and d.hand != "correction":
        errs.append(f"{d.key}: needs_review without a reason visible in the truth")
    for T in exp["totals"]:
        if T["label"] in ("合計", "年間合計", "総合計") or T["label"].startswith("合計"):
            if T["amount"] != sum(r["billed_amount"] for r in exp["records"]):
                errs.append(f"{d.key}: total {T['amount']} != sum of records")
    with fitz.open(final) as doc:
        md = {k: v for k, v in (doc.metadata or {}).items() if v and k not in ("format", "encryption")}
        if md:
            errs.append(f"{d.key}: metadata left: {md}")
        if doc.xref_xml_metadata():
            errs.append(f"{d.key}: XMP metadata left")
        if d.render["mode"] == "scan":
            t = "".join(p.get_text() for p in doc).strip()
            if t:
                errs.append(f"{d.key}: scanned PDF has a text layer ({len(t)} chars)")
            if any(p.get_fonts() for p in doc):
                errs.append(f"{d.key}: scanned PDF has fonts")
        if doc.page_count != len(texts):
            errs.append(f"{d.key}: page count {doc.page_count} != {len(texts)}")
    return errs


def ocr_legibility(final: Path, truth: dict, tess: Path) -> dict:
    """QA only (never used as ground truth): does plain Tesseract (jpn, 300 dpi, no preprocessing) recover the printed
    numeric tokens of a scanned PDF? Gives a rough difficulty figure for each scan."""
    import fitz
    tokens = set()
    for r in truth["expected"]["records"]:
        for fld in ("billed_amount", "usage_amount", "customer_number"):
            for e in r["evidence"].get(fld, []):
                tokens.add(re.sub(r"\D", "", e["text"]))
    tokens.discard("")
    out = []
    with fitz.open(final) as doc:
        for p in doc:
            png = p.get_pixmap(dpi=300).tobytes("png")
            res = subprocess.run([str(tess), "stdin", "stdout", "-l", "jpn", "--psm", "6"], input=png, capture_output=True)
            out.append(res.stdout.decode("utf-8", "replace"))
    digits = re.sub(r"\D", "", re.sub(r"[,\s]", "", "".join(out)))
    found = sorted(t for t in tokens if t in digits)
    return {"numeric_tokens": len(tokens), "found_by_plain_tesseract": len(found)}


# ====================================================================== main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE.parent))
    ap.add_argument("--seed", type=int, default=20261203)
    ap.add_argument("--no-ocr-qa", action="store_true")
    a = ap.parse_args()
    out = Path(a.out)
    inp, gt, build_dir = out / "input", out / "ground_truth", HERE / "build"
    for p in (inp, build_dir):
        if p.exists():
            shutil.rmtree(p)
        p.mkdir(parents=True)
    gt.mkdir(parents=True, exist_ok=True)
    names_rng = random.Random(f"{a.seed}:names")
    allds = docs(a.seed)
    assert len(allds) == 30, len(allds)
    names = set()
    truths, manifest, problems, qa = [], [], [], {}
    tess = HERE.parents[2] / ".tools" / "ocr" / "bin" / "tesseract"
    for d in allds:
        while True:
            name = f"{names_rng.getrandbits(40):010x}.pdf"
            if name not in names:
                names.add(name)
                break
        final = inp / name
        vec, b, hand_pages = build(d, build_dir, final, random.Random(f"{a.seed}:render:{d.key}"))
        t = truth_for(d, b, name)
        t["hand_pages"] = hand_pages
        problems += verify(d, b, vec, final, t)
        truths.append(t)
        manifest.append({"file_name": name, "doc_key": d.key, "category": d.category, "document_type": d.utility,
                         "render": d.render["mode"], "pages": max(e.page for e in b.evs),
                         "sha256": hashlib.sha256(final.read_bytes()).hexdigest()})
        if d.render["mode"] == "scan" and not a.no_ocr_qa and tess.exists():
            qa[d.key] = ocr_legibility(final, t, tess)
        print(f"{d.key:3s} {d.category:22s} {d.render['mode']:6s} -> {name}", file=sys.stderr)
    truths.sort(key=lambda t: t["file_name"])
    manifest.sort(key=lambda m: m["file_name"])
    (gt / "ground_truth.json").write_text(json.dumps({"seed": a.seed, "documents": truths}, ensure_ascii=False, indent=1))
    (gt / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1))
    (gt / "verification.json").write_text(json.dumps({"problems": problems, "scan_ocr_qa": qa}, ensure_ascii=False, indent=1))
    print(json.dumps({"documents": len(truths), "problems": problems, "scan_ocr_qa": qa}, ensure_ascii=False, indent=1))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
