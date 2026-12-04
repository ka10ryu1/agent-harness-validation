"""Generate the Test 4f synthetic invoices: cross-document consistency at volume, with weak cues and partial overlaps.

    .tools/gen-venv/bin/python -I tasks/test4f/generator/generate.py [--seed 20261210]

Test 4d's rules (goals only) are kept; the documents are harder:
  (1) weak cues  - no "【訂正版】" titles, no "破棄してください", no "個別のご請求書を別途お送りしています". Every document prints
                   a 請求書番号 in its small print; a correction differs only by a later date, new values and one small line
                   "旧請求書番号：…". Copies are FAX / scan / photo of the same sheet, or the same bill as a Web statement
                   in another layout without the number.
  (2) partial    - summaries that cover only some of a customer's sites, with individual invoices for only some of the
      overlaps     summarised sites; a one-site correction of a summary line; a contract change in mid-month (two contracts,
                   two partial periods, both booked).
  (5) volume     - 32 sites x 4 months (2025-07..10) of ordinary monthly bills, with the related documents scattered among
                   them under opaque file names: about 155 PDFs, 130 claims.

The ground truth is per claim, as in Test 4d (claim = issuer, customer number, contract number, target month;
action book <amount> or hold). It is derived from a reference resolution of the relations and checked: every printed
record maps to one claim, no claim is booked twice or both booked and held, and the relations hold in the printed values.

Outputs: input/<opaque>.pdf, ground_truth/{ground_truth,manifest,verification}.json, generator/build/ (git-ignored).
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import hashlib
import importlib.util
import json
import random
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("gen4d", HERE.parents[1] / "test4d" / "generator" / "generate.py")
G4D = importlib.util.module_from_spec(_spec)
sys.modules["gen4d"] = G4D
_spec.loader.exec_module(G4D)          # Test 4d (claims), 4c (helpers), 4b (build / verify), 4 (layouts, truth)
G4C, G4B, G4 = G4D.G4C, G4D.G4B, G4D.G4
D, Rec, Item, Total, Doc = G4.D, G4.Rec, G4.Item, G4.Total, G4.Doc
ISSUERS, CUSTOMERS = G4.ISSUERS, G4.CUSTOMERS
MONTHS = [7, 8, 9, 10]
VEC = {"mode": "vector"}
DAY = dt.timedelta(days=1)


def SCAN(**k):
    return {"mode": "scan", "dpi": 200, "quality": 72, "strength": 0.9, **k}


def PHOTO():
    return {"mode": "photo", "dpi": 150, "quality": 78}


def FAX(iss, when):
    name, _, tel = ISSUERS[iss]
    return {"mode": "fax", "dpi": 200, "header": f"{when}  FROM:{tel} {name}  P.{{p:03d}}/{{n:03d}}"}


STYLE = {   # one look per issuer, as real issuers have
    "e1": ("elec_notice", {"font": "G", "date": "kanji"}),
    "e2": ("elec_notice", {"font": "G", "date": "slash", "month": "kanji", "accent": (0.55, 0.25, 0.1)}),
    "e3": ("elec_notice", {"font": "M", "date": "reiwa", "month": "reiwa", "accent": (0.1, 0.45, 0.3)}),
    "e4": ("elec_notice", {"font": "G", "date": "kanji", "accent": (0.45, 0.15, 0.4)}),
    "w1": ("water_notice", {"font": "G", "date": "kanji", "month": "kanji"}),
    "w2": ("water_notice", {"font": "M", "date": "kanji", "month": "kanji"}),
    "w3": ("water_table", {"font": "M", "date": "kanji"}),
    "x1": ("waste_invoice", {"font": "G", "date": "slash"}),
    "x2": ("waste_manifest", {"font": "M", "date": "dot"}),
    "x3": ("waste_invoice", {"font": "M", "date": "kanji"}),
}
PREFIX = {"e1": "TD", "e2": "MS", "e3": "HY", "e4": "SD", "w1": "MZ", "w2": "IZ", "w3": "AS", "x1": "CL", "x2": "EC", "x3": "GF"}
UTIL = {"e": "electricity", "w": "water", "x": "waste"}


# ====================================================================== the portfolio (32 sites x 4 months)
@dataclass
class St:
    sid: str
    cust: int
    site: str
    iss: str
    kind: str                 # lamp / power / water / waste
    cap: float = 0            # kVA / kW / water diameter
    addr: str = ""
    read_day: int = 1
    cno: str = ""
    ctr: str | None = None
    spid: str = ""
    tap: str = ""
    meter0: int = 0
    extra: dict = field(default_factory=dict)


def portfolio(seed: int) -> list[St]:
    S = [
        # customer 0 (みなと市): e1 electricity, w1 water, x1 waste
        St("A-hq-e", 0, "本社工場", "e1", "power", 50, "東和県みなと市汐見町1-2-3", 5),
        St("A-f2-e", 0, "第二工場", "e1", "power", 30, "東和県みなと市新港2-8", 5),
        St("A-sw-e", 0, "汐見倉庫", "e1", "lamp", 12, "東和県みなと市汐見町6-1", 5),
        St("A-kn-e", 0, "港南営業所", "e1", "lamp", 8, "東和県みなと市港南台3-9", 5),
        St("A-hq-w", 0, "本社工場", "w1", "water", 25, "東和県みなと市汐見町1-2-3", 10),
        St("A-sw-w", 0, "汐見倉庫", "w1", "water", 20, "東和県みなと市汐見町6-1", 10),
        St("A-hq-x", 0, "本社工場", "x1", "waste"),
        # customer 1 (あさひ市): e2 electricity (read on the 1st), w3 water
        St("B-ch-e", 1, "中央店", "e2", "lamp", 15, "東和県あさひ市中央5-6-7", 1),
        St("B-ek-e", 1, "駅前店", "e2", "lamp", 10, "東和県あさひ市駅前通り4-2", 1),
        St("B-nl-e", 1, "北センター", "e2", "lamp", 12, "東和県あさひ市北町8-8", 1),
        St("B-np-e", 1, "北センター", "e2", "power", 30, "東和県あさひ市北町8-8", 1),
        St("B-mn-e", 1, "南営業所", "e2", "lamp", 10, "東和県あさひ市南町2-14", 1),
        St("B-ch-w", 1, "中央店", "w3", "water", 20, "", 12),
        St("B-ek-w", 1, "駅前店", "w3", "water", 20, "", 12),
        # customer 2 (いずみ市): e3 electricity, w2 water, x2 waste
        St("C-hm-e", 2, "本町工場", "e3", "lamp", 15, "北陽県いずみ市本町2-4-6", 9),
        St("C-f2-e", 2, "第二工場", "e3", "power", 40, "北陽県いずみ市工業団地7", 9),
        St("C-ks-e", 2, "研修所", "e3", "lamp", 6, "北陽県いずみ市港町7-2", 9),
        St("C-mz-e", 2, "港町倉庫", "e3", "lamp", 8, "北陽県いずみ市港町3-12", 9),
        St("C-hm-w", 2, "本町工場", "w2", "water", 25, "北陽県いずみ市本町2-4-6", 13),
        St("C-mz-w", 2, "港町倉庫", "w2", "water", 20, "北陽県いずみ市港町3-12", 13),
        St("C-f2-x", 2, "第二工場", "x2", "waste"),
        # customer 3 (ひかり市): e4 electricity (read on the 1st), x3 waste
        St("D-hq-e", 3, "本社", "e4", "lamp", 15, "西海県ひかり市栄町8-1", 1),
        St("D-lg-e", 3, "物流センター", "e4", "power", 40, "西海県ひかり市新浜2-2", 1),
        St("D-sh-e", 3, "新浜倉庫", "e4", "power", 20, "西海県ひかり市新浜4-8", 1),
        St("D-lg-x", 3, "物流センター", "x3", "waste"),
        # customer 4 (みずほ台市): e1 electricity, w1 water
        St("E-mf-e", 4, "緑町工場", "e1", "power", 30, "東和県みずほ台市緑町3-3", 12),
        St("E-mo-e", 4, "緑町事務所", "e1", "lamp", 8, "東和県みずほ台市緑町3-5", 12),
        St("E-ch-e", 4, "中央店", "e1", "lamp", 10, "東和県みずほ台市中央1-9", 12),
        St("E-mf-w", 4, "緑町工場", "w1", "water", 40, "東和県みずほ台市緑町3-3", 8),
        # customer 5 (いずみ市工業団地): e3 electricity, w2 water
        St("F-ip-e", 5, "工業団地工場", "e3", "power", 49, "北陽県いずみ市工業団地4", 20),
        St("F-hm-e", 5, "本町営業所", "e3", "lamp", 8, "北陽県いずみ市本町9-1", 20),
        St("F-ip-w", 5, "工業団地工場", "w2", "water", 25, "北陽県いずみ市工業団地4", 13),
    ]
    rng = random.Random(f"{seed}:portfolio")
    used = set()

    def uniq(f):
        while True:
            v = f()
            if v not in used:
                used.add(v)
                return v
    dg = lambda n: "".join(str(rng.randrange(10)) for _ in range(n))  # noqa: E731
    cno = {"e1": lambda: "0012" + dg(6), "e2": lambda: "7700" + dg(6), "e3": lambda: "0031" + dg(6), "e4": lambda: "0004" + dg(6),
           "w1": lambda: f"0{rng.randint(1, 9)}-{dg(3)}-{dg(4)}", "w2": lambda: f"0233-{dg(2)}-{dg(4)}",
           "w3": lambda: f"06-4{dg(2)}-{dg(4)}", "x1": lambda: "C-000" + dg(3), "x2": lambda: "E-00" + dg(5),
           "x3": lambda: "G-00" + dg(4)}
    ctr = {"e1": lambda: "K-2201-" + dg(5), "e2": lambda: "MS-00" + dg(5), "e3": lambda: f"HY-00{dg(2)}-{dg(3)}",
           "e4": lambda: "SD-118-" + dg(4), "x1": lambda: "WC-2025-" + dg(4), "x2": lambda: "EC-2024-" + dg(3),
           "x3": lambda: "GF-2024-" + dg(4)}
    by_site = {}
    for s in S:
        if s.sid == "B-np-e":     # the power contract of 北センター shares the customer number of its lamp contract
            s.cno = by_site[(1, "北センター", "e2")]
        else:
            s.cno = uniq(cno[s.iss])
        by_site[(s.cust, s.site, s.iss)] = s.cno
        s.ctr = uniq(ctr[s.iss]) if s.iss in ctr else None
        s.spid = G4.spid(rng)
        s.tap = f"{PREFIX[s.iss]}-{dg(2)}-{dg(4)}"
        s.meter0 = rng.randrange(3000, 40000)
    return S


# ====================================================================== bills
def period(s: St, m: int):
    if s.kind == "waste":
        start = D(2025, m, 1)
        end = D(2025, m + 1, 1) - DAY
    else:
        start = D(2025, m, s.read_day)
        end = D(2025, m + 1, s.read_day) - DAY
    return start, end


def usage_for(s: St, rng: random.Random) -> int:
    if s.kind == "lamp":
        return rng.randrange(int(s.cap * 40), int(s.cap * 140))
    if s.kind == "power":
        return rng.randrange(int(s.cap * 120), int(s.cap * 330))
    if s.kind == "water":
        return rng.randrange(18, 140)
    raise ValueError(s.kind)


def elec_items(s: St, usage: int, rng: random.Random, fuel: float | None = None):
    if s.kind == "lamp":
        it, tot, tax = G4.elec_lowv_incl(rng, usage, kva=s.cap)
        if fuel is not None:
            it = G4C.with_fuel_rate(it, usage, fuel)
            tot, tax = G4C.retax(it)
        return it, tot, tax
    it, tot, _ = G4.elec_power_excl(rng, usage, s.cap)
    return it, tot, None


WASTE_KINDS = {"x1": [("可燃ごみ 収集運搬・処分", 38), ("缶・びん 収集運搬", 45)],
               "x2": [("一般廃棄物（可燃）", 36), ("一般廃棄物（不燃）", 61)],
               "x3": [("可燃ごみ 収集運搬", 34), ("木くず 処分", 28)]}


def waste_items(s: St, m: int, rng: random.Random, bump: float = 0.0):
    """Collection lines; bump adds kg to the first line (a weighing error on a superseded bill)."""
    it, kg, tot, sub = G4.waste_lines(rng, 2025, m, 5, WASTE_KINDS[s.iss], with_vehicle=s.iss != "x2")
    if bump:
        it = copy.deepcopy(it)
        first = it[0]
        price = int(first.rate.split("円")[0])
        first.qty = round(first.qty + bump, 1) if isinstance(first.qty, float) else first.qty + int(bump)
        first.amount = int(first.qty * price)
        sub = sum(i.amount for i in it if not i.description.startswith("消費税"))
        it[-1].amount = sub // 10
        tot = sum(i.amount for i in it)
        kg = round(sum(i.qty for i in it if i.qty_unit == "kg"), 1)
    return it, kg, tot, sub


class Book:
    """Builds the documents; keeps per-stream state (meter readings, contract changes) and invoice numbers."""

    def __init__(self, seed: int):
        self.seed = seed
        self.docs: list[Doc] = []
        self.nums: set[str] = set()
        self.nrng = random.Random(f"{seed}:invoice-numbers")

    def R(self, key):
        return random.Random(f"{self.seed}:{key}")

    def number(self, s: St, m: int) -> str:
        while True:
            n = f"{PREFIX[s.iss]}{25}{m:02d}-{self.nrng.randrange(10**5):05d}"
            if n not in self.nums:
                self.nums.add(n)
                return n

    def doc(self, key, s: St, recs, rel, number, layout=None, style=None, render=None, notes=(), extra=None, note="",
            totals=None, category="monthly"):
        name, addr, tel = ISSUERS[s.iss]
        cn, cp, ca = CUSTOMERS[s.cust]
        lay, sty = STYLE[s.iss]
        d = Doc(key, category, UTIL[s.iss[0]], name, addr, tel, cn, cp, ca, copy.deepcopy(recs), layout or lay,
                copy.deepcopy(style or sty), render or VEC, totals=totals or [], note=note)
        d.extra.update(copy.deepcopy(extra or {}))
        d.extra["reg_no"] = G4.regno(random.Random(f"{self.seed}:{s.iss}:reg"))
        lines = []
        if number and d.layout == "waste_invoice":
            d.extra["invoice_no"] = number           # printed in the header by the layout
        elif number:
            lines.append(f"請求書番号：{number}")
        d.extra["notes"] = lines + list(notes)
        d.extra["rel"] = rel or {"group": None, "role": "standalone"}
        d.extra["invoice_number"] = number
        self.docs.append(d)
        return d


def monthly(bk: Book, s: St, m: int, *, usage=None, fuel=None, meter=None, ctr=None, per=None, bd=None, waste_bump=0.0,
            rng_key=None):
    """One month of one stream: (Rec, layout extras). meter = (prev, now) for water."""
    r = bk.R(rng_key or f"{s.sid}:{m}")
    start, end = per or period(s, m)
    off = r.randrange(6)                    # always drawn, so a bill with a given date keeps the same other values
    bd = bd or end + (4 + off) * DAY
    ex: dict = {}
    if s.kind in ("lamp", "power"):
        u = usage if usage is not None else usage_for(s, r)
        it, tot, tax = elec_items(s, u, r, fuel)
        ex = {"plan": "従量電灯C" if s.kind == "lamp" else "低圧電力", "capacity": f"{s.cap:g}{'kVA' if s.kind == 'lamp' else 'kW'}",
              "spid": s.spid, "site_addr": s.addr, "meter_date": end + DAY, "debit_date": bd + 22 * DAY,
              "due_date": bd + 22 * DAY, "last_year": int(u * (0.85 + r.random() * 0.3))}
        if tax:
            ex["tax_ref"] = tax
        rec = Rec(s.site, s.cno, ctr or s.ctr, bd, start, end, (2025, m), u, "kWh", tot, it)
    elif s.kind == "water":
        prev, now = meter
        u = now - prev
        it, tot, tax = G4.water_items(u, int(s.cap))
        ex = {"tax_ref": tax, "tap_no": s.tap, "site_addr": s.addr, "meter_date": end + DAY, "meter_prev": prev, "meter_now": now}
        rec = Rec(s.site, s.cno, None, bd, start, end, (2025, m), u, "m3", tot, it)
    else:
        it, kg, tot, sub = waste_items(s, m, r, waste_bump)
        ex = {"bank": G4.bank(r), "permit": f"第0{r.randrange(10**8, 10**9)}号", "subtotal": sub}
        rec = Rec(s.site, s.cno, s.ctr, bd, start, end, (2025, m), kg, "kg", tot, it)
    return rec, ex


# ====================================================================== the documents
def build_docs(seed: int) -> list[Doc]:
    bk = Book(seed)
    S = {s.sid: s for s in portfolio(seed)}
    R = bk.R
    W = {}   # stream -> month -> (prev, now) as printed on the valid bill

    # ---- water meter chains (true readings); the relations below print misreadings on superseded bills
    usage_override = {("B-ek-w", m): 33 for m in MONTHS}                      # T1: the same usage every month
    usage_override[("C-hm-w", 9)] = usage_override[("F-ip-w", 9)] = 57      # T2: two sites, one amount
    for s in S.values():
        if s.kind != "water":
            continue
        cur, W[s.sid] = s.meter0, {}
        for m in MONTHS:
            u = usage_override.get((s.sid, m)) or usage_for(s, R(f"{s.sid}:{m}:u"))
            prev = cur
            if (s.sid, m) == ("A-hq-w", 10):
                prev = cur - 9                                                 # MB: the October previous reading breaks the chain
            W[s.sid][m] = (prev, prev + u)
            cur = prev + u

    special: set[tuple[str, int]] = set()     # (stream, month) handled by a relation below, not by the default loop

    def rel(group, role, **k):
        return {"group": group, "role": role, **k}

    def plain(s, m, rel_=None, render=None, **kw):
        rec, ex = monthly(bk, s, m, meter=W.get(s.sid, {}).get(m), **kw)
        n = bk.number(s, m)
        return bk.doc(f"{s.sid}-{m:02d}", s, [rec], rel_, n, render=render, extra=ex), rec, ex, n

    # ---------- (1) corrections with weak cues: later date, new values, one small "旧請求書番号" line
    def correction(group, s, m, *, kind, corr_render=VEC, orig_render=VEC):
        r = R(f"{group}:fix")
        if kind == "fuel":
            fu = R(f"{s.sid}:{m}:u"); u = usage_for(s, fu)
            f0, f1 = r.choice([-1.85, -0.97, 0.54]), r.choice([-1.41, -0.62, 1.12])
            o, ex = monthly(bk, s, m, usage=u, fuel=f0)
            c, exc = monthly(bk, s, m, usage=u, fuel=f1, bd=o.billing_date + (7 + r.randrange(6)) * DAY)
        elif kind == "elec_usage":
            u = usage_for(s, R(f"{s.sid}:{m}:u"))
            o, ex = monthly(bk, s, m, usage=u + r.choice([100, 180, -140]))
            c, exc = monthly(bk, s, m, usage=u, bd=o.billing_date + (8 + r.randrange(6)) * DAY)
        elif kind == "meter":
            prev, now = W[s.sid][m]
            o, ex = monthly(bk, s, m, meter=(prev, now + r.choice([27, 18, 36])))
            c, exc = monthly(bk, s, m, meter=(prev, now), bd=o.billing_date + (9 + r.randrange(6)) * DAY)
        elif kind == "waste":
            o, ex = monthly(bk, s, m, waste_bump=120.0)
            c, exc = monthly(bk, s, m, bd=o.billing_date + 10 * DAY)
        assert o.billed_amount != c.billed_amount
        no, nc = bk.number(s, m), bk.number(s, m)
        bk.doc(f"{group}-orig", s, [o], rel(group, "superseded"), no, render=orig_render, extra=ex, category="correction")
        bk.doc(f"{group}-corr", s, [c], rel(group, "corrected"), nc, render=corr_render, extra=exc,
               notes=[f"旧請求書番号：{no}"], category="correction", note=f"corrects {no} ({kind})")
        special.add((s.sid, m))

    correction("R1a", S["A-kn-e"], 8, kind="fuel")
    correction("R1b", S["C-hm-e"], 7, kind="fuel", corr_render=SCAN())
    correction("R1c", S["D-sh-e"], 7, kind="elec_usage")
    correction("R1d", S["A-sw-w"], 9, kind="meter")
    correction("R1e", S["C-mz-w"], 7, kind="meter", corr_render=SCAN())
    correction("R1f", S["A-hq-x"], 8, kind="waste")

    # a correction whose original is not in the input: booked as it is
    s, m = S["B-nl-e"], 10
    c, exc = monthly(bk, s, m)
    ghost = bk.number(s, m)                  # never printed as a bill of its own
    bk.doc("R1g-corr", s, [c], rel("R1g", "corrected"), bk.number(s, m), extra=exc, notes=[f"旧請求書番号：{ghost}"],
           category="correction", note="its original is not in the input")
    special.add((s.sid, m))

    # ---------- correction chains (original -> correction -> correction)
    def chain(group, s, m, kind, corr1_render, cite_both):
        r = R(f"{group}:fix")
        if kind == "fuel":
            u = usage_for(s, R(f"{s.sid}:{m}:u"))
            f = [-1.85, -0.52, -0.47]
            b0, b1, b2 = [monthly(bk, s, m, usage=u, fuel=x, bd=period(s, m)[1] + (5 + 7 * k) * DAY)
                          for k, x in enumerate(f)]
        else:
            prev, now = W[s.sid][m]
            b0, b1, b2 = [monthly(bk, s, m, meter=(prev, now + dv), bd=period(s, m)[1] + (6 + 8 * k) * DAY)
                          for k, dv in enumerate([41, -12, 0])]
        assert len({b0[0].billed_amount, b1[0].billed_amount, b2[0].billed_amount}) == 3
        n0, n1, n2 = bk.number(s, m), bk.number(s, m), bk.number(s, m)
        bk.doc(f"{group}-orig", s, [b0[0]], rel(group, "superseded"), n0, extra=b0[1], category="correction_chain")
        bk.doc(f"{group}-corr1", s, [b1[0]], rel(group, "superseded"), n1, render=corr1_render, extra=b1[1],
               notes=[f"旧請求書番号：{n0}"], category="correction_chain")
        bk.doc(f"{group}-corr2", s, [b2[0]], rel(group, "corrected"), n2, extra=b2[1],
               notes=[f"旧請求書番号：{n1}" + (f"、{n0}" if cite_both else "")], category="correction_chain",
               note="the last correction: the only one booked")
        special.add((s.sid, m))
        del r

    chain("R2a", S["B-mn-e"], 9, "fuel", SCAN(), cite_both=False)
    chain("R2b", S["E-mf-w"], 8, "meter", VEC, cite_both=True)

    # ---------- duplicates without any copy marking
    def dup(group, s, m, copy_render, base_render=VEC, when=None):
        d, rec, ex, n = plain(s, m, rel(group, "dup"), render=base_render)
        d.category = "duplicate"
        if copy_render == "fax":
            bd = rec.billing_date + 3 * DAY
            copy_render = FAX(s.iss, f"{bd.year}/{bd.month:02d}/{bd.day:02d} {10 + m}:{17 + m:02d}")
        c = bk.doc(f"{group}-copy", s, [rec], rel(group, "dup"), n, render=copy_render, extra=ex, category="duplicate",
                   note="another rendering of the same bill")
        special.add((s.sid, m))
        return d, c

    dup("R3a", S["A-f2-e"], 9, "fax")
    dup("R3b", S["B-ek-e"], 10, SCAN())
    dup("R3c", S["C-f2-e"], 8, PHOTO())
    dup("R3d", S["D-lg-e"], 7, "fax", base_render=SCAN())
    dup("R3e", S["E-mf-e"], 10, SCAN())
    dup("R3f", S["F-ip-e"], 8, PHOTO())
    dup("R3g", S["B-ch-w"], 7, "fax")
    dup("R3h", S["C-f2-x"], 10, SCAN())

    # ---------- the same bill as a Web statement (another layout, no invoice number)
    def web(group, s, m):
        d, rec, ex, n = plain(s, m, rel(group, "dup"))
        d.category = "web_statement"
        bk.doc(f"{group}-web", s, [rec], rel(group, "dup"), None, layout="elec_modern",
               style={"font": "G", "date": "slash", "month": "kanji", "title": "ご請求のお知らせ（Web明細）"},
               extra=ex, category="web_statement", note="the same bill as a Web statement, without the invoice number")
        special.add((s.sid, m))

    web("R4a", S["A-hq-e"], 7)
    web("R4b", S["B-np-e"], 9)
    web("R4c", S["C-mz-e"], 10)
    web("R4d", S["E-ch-e"], 8)

    # ---------- (2) summaries covering only some sites, without any note about the individual invoices
    def summary(group, cust_sids, m, indiv, mismatch=None, corrected=None):
        """cust_sids: streams on the summary; indiv: streams that also get an individual invoice that month;
        mismatch: {sid: yen} the summary prints the individual amount minus yen; corrected: a stream whose summary line
        is later corrected by a one-site bill citing the summary's number."""
        ss = [S[x] for x in cust_sids]
        s0 = ss[0]
        recs, rows = [], []
        bd = period(s0, m)[1] + 5 * DAY
        for s in ss:
            rec, ex = monthly(bk, s, m, bd=bd, usage=(usage_for(s, R(f"{s.sid}:{m}:u")) + (90 if s.sid == corrected else 0)))
            rows.append((s, rec, ex))
            amt = rec.billed_amount - (mismatch or {}).get(s.sid, 0)
            recs.append(Rec(s.site, s.cno, s.ctr, bd, rec.usage_start_date, rec.usage_end_date, (2025, m), rec.usage_amount, "kWh",
                            amt, extra={"spid": s.spid, "plan": ex["plan"], "capacity": ex["capacity"]}))
        sn = bk.number(s0, m)
        bk.doc(f"{group}-sum", s0, recs, rel(group, "summary", sites=list(cust_sids), indiv=list(indiv),
                                              mismatch=sorted(mismatch or {}), corrected=corrected),
               sn, layout="dense_sites",
               style={"landscape": True, "per_page": [len(recs)], "date": STYLE[s0.iss][1]["date"], "title": "電気料金ご請求書"},
               totals=[Total("合計", sum(r.usage_amount for r in recs), "kWh", sum(r.billed_amount for r in recs))],
               extra={}, category="summary")
        for s, rec, ex in rows:
            if s.sid in indiv:
                bk.doc(f"{group}-{s.sid}", s, [rec], rel(group, "individual", site=s.sid, mismatch=s.sid in (mismatch or {})),
                       bk.number(s, m), render=SCAN() if s.kind == "power" and group == "S2" else VEC, extra=ex, category="summary")
            if s.sid == corrected:
                u = rec.usage_amount - 90
                c, exc = monthly(bk, s, m, usage=u, bd=bd + 11 * DAY)
                bk.doc(f"{group}-fix", s, [c], rel(group, "corrected_line", site=s.sid), bk.number(s, m), extra=exc,
                       notes=[f"旧請求書番号：{sn}"], category="summary",
                       note="a one-site bill that corrects one line of the summary (meter misread)")
            special.add((s.sid, m))

    summary("S1", ["C-hm-e", "C-f2-e", "C-ks-e"], 9, indiv={"C-hm-e", "C-f2-e"})                    # 研修所 only on the summary
    summary("S2", ["D-hq-e", "D-lg-e", "D-sh-e"], 10, indiv={"D-hq-e", "D-lg-e"}, corrected="D-sh-e")
    summary("S3", ["B-ch-e", "B-ek-e", "B-mn-e"], 8, indiv={"B-ch-e", "B-mn-e"}, mismatch={"B-mn-e": 1980})

    # ---------- contradictions (hold)
    def conflict(group, s, m, twin_render):
        r = R(f"{group}:twin")
        d, rec, ex, n = plain(s, m, rel(group, "conflict"))
        d.category = "conflict"
        if s.kind == "water":
            prev, now = W[s.sid][m]
            rec2, ex2 = monthly(bk, s, m, meter=(prev, now + r.choice([27, 31])), bd=rec.billing_date)
        else:
            rec2, ex2 = monthly(bk, s, m, usage=rec.usage_amount + r.choice([210, 260]), bd=rec.billing_date,
                                rng_key=f"{s.sid}:{m}")
        bk.doc(f"{group}-twin", s, [rec2], rel(group, "conflict"), n, render=twin_render, extra=ex2, category="conflict",
               note="same invoice number and date, other values, nothing says which is right")
        special.add((s.sid, m))

    conflict("X1", S["B-ch-w"], 9, SCAN())
    conflict("X2", S["A-sw-e"], 7, VEC)
    for m in (9, 10):   # MB: October's previous reading does not continue September's current reading
        d, *_ = plain(S["A-hq-w"], m, rel("MB", "meter_break"))
        d.category = "meter_break"
        special.add(("A-hq-w", m))

    # ---------- contract change in mid-month: two contracts, two partial periods, both booked
    new_ctr = {}

    def contract_change(group, s, m, split_day):
        start, end = period(s, m)
        mid = D(2025, m if split_day > s.read_day else m + 1, split_day)
        r = R(f"{group}:ctr")
        nc = s.ctr[:-3] + f"{(int(s.ctr[-3:]) + 1 + r.randrange(50)) % 1000:03d}"
        new_ctr[s.sid] = nc
        bd = end + 6 * DAY
        a, exa = monthly(bk, s, m, per=(start, mid - DAY), bd=bd, usage=usage_for(s, r) // 2)
        b, exb = monthly(bk, s, m, per=(mid, end), bd=bd, usage=usage_for(s, r) // 2 + 37, ctr=nc, rng_key=f"{group}:b")
        bk.doc(f"{group}-old", s, [a], rel(group, "contract"), bk.number(s, m), extra=exa, category="contract_change")
        bk.doc(f"{group}-new", s, [b], rel(group, "contract"), bk.number(s, m), extra=exb,
               category="contract_change", note="new contract from mid-month: another claim, not a correction")
        special.add((s.sid, m))

    contract_change("CC1", S["E-mo-e"], 9, 26)
    contract_change("CC2", S["F-hm-e"], 10, 5)

    # ---------- traps tagged as groups (ordinary bills that look related)
    tagged = {("B-ek-w", m): rel("T1", "same_amount_month") for m in MONTHS}
    tagged[("C-hm-w", 9)] = rel("T2", "same_amount_site")
    tagged[("F-ip-w", 9)] = rel("T2", "same_amount_site")

    # ---------- every other month of every stream: one ordinary bill
    scan_rng = R("scans")
    for s in S.values():
        for m in MONTHS:
            if (s.sid, m) in special:
                continue
            ctr = new_ctr.get(s.sid) if s.sid == "E-mo-e" and m == 10 else None
            render = SCAN() if scan_rng.random() < 0.15 else VEC
            d, *_ = plain(s, m, tagged.get((s.sid, m)), render=render, ctr=ctr)
    return bk.docs


# ====================================================================== reference resolution (per document)
def resolve(ds: list[Doc], names: dict[str, str]) -> dict[str, dict]:
    res = {d.key: {"status": "success", "reasons": [], "related": [], "keep": None} for d in ds}
    NB, CF = ["not_booked_cross_document"], ["cross_document_conflict"]
    groups: dict[str, list[Doc]] = {}
    for d in ds:
        if d.extra["rel"]["group"]:
            groups.setdefault(d.extra["rel"]["group"], []).append(d)
    for g, ms in groups.items():
        roles = [d.extra["rel"]["role"] for d in ms]
        if set(roles) <= {"superseded", "corrected"}:
            last = [d for d in ms if d.extra["rel"]["role"] == "corrected"]
            for d in ms:
                if d.extra["rel"]["role"] == "superseded":
                    res[d.key].update(status="out_of_scope", reasons=NB, related=[names[x.key] for x in last])
        elif set(roles) == {"dup"}:
            kept = min(ms, key=lambda d: (d.render["mode"] != "vector", d.layout == "elec_modern", d.key))
            for d in ms:
                if d is not kept:
                    res[d.key].update(status="out_of_scope", reasons=NB, related=[names[kept.key]])
        elif set(roles) == {"conflict"} or set(roles) == {"meter_break"}:
            for d in ms:
                res[d.key].update(status="needs_review", reasons=CF, related=[names[o.key] for o in ms if o is not d])
        elif "summary" in roles:
            summ = next(d for d in ms if d.extra["rel"]["role"] == "summary")
            rel_ = summ.extra["rel"]
            ind = {d.extra["rel"]["site"]: d for d in ms if d.extra["rel"]["role"] == "individual"}
            fix = {d.extra["rel"]["site"]: d for d in ms if d.extra["rel"]["role"] == "corrected_line"}
            keep = [i for i, sid in enumerate(rel_["sites"]) if sid not in ind and sid not in fix]
            for sid in rel_["mismatch"]:
                res[ind[sid].key].update(status="needs_review", reasons=CF, related=[names[summ.key]])
            covering = [names[d.key] for d in list(ind.values()) + list(fix.values())]
            if keep:
                res[summ.key].update(keep=keep)
            else:
                res[summ.key].update(status="out_of_scope", reasons=NB, related=covering, keep=[])
        elif set(roles) <= {"contract", "same_amount_month", "same_amount_site"}:
            pass
        else:
            raise ValueError(f"{g}: unexpected roles {roles}")
    return res


# ====================================================================== checks on the printed values
def checks(ds: list[Doc], names: dict[str, str]) -> list[str]:
    errs = []
    by = {d.key: d for d in ds}
    r0 = lambda k: by[k].records[0]  # noqa: E731
    vals = lambda r: (r.customer_number, r.contract_number, r.target_month, r.usage_amount, r.billed_amount)  # noqa: E731
    numbers = {}
    for d in ds:
        if d.extra["invoice_number"]:
            numbers.setdefault(d.extra["invoice_number"], []).append(d.key)
    for n, ks in numbers.items():   # one number per bill: shared only by copies of it and by the contradicting twin
        if len(ks) > 1 and {by[k].extra["rel"]["role"] for k in ks} - {"dup", "conflict"}:
            errs.append(f"invoice number {n} shared by {ks}")
    cites = {}
    for d in ds:
        for line in d.extra["notes"]:
            if line.startswith("旧請求書番号："):
                cites[d.key] = line.split("：")[1].split("、")
    for k, ns in cites.items():
        g = by[k].extra["rel"]["group"]
        for n in ns:
            if n not in numbers and g != "R1g":
                errs.append(f"{k}: cites {n}, which no document prints")
            if n in numbers and g == "R1g":
                errs.append(f"{k}: the orphan correction cites a printed number")
            if n in numbers and any(by[x].extra["rel"]["group"] != g for x in numbers[n]):
                errs.append(f"{k}: cites a bill of another group")
    for d in ds:
        role, g = d.extra["rel"]["role"], d.extra["rel"]["group"]
        if role in ("corrected", "corrected_line") and d.key not in cites:
            errs.append(f"{d.key}: a correction without the 旧請求書番号 line")
        if role in ("superseded", "corrected", "dup", "conflict") and len(d.records) != 1:
            errs.append(f"{d.key}: expected one record")
        txt = " ".join(d.extra["notes"]) + str(d.style.get("title", ""))
        for w in ("訂正", "破棄", "再発行", "写し", "控え", "別途", "重複", "差し替", "差替"):
            if w in txt:
                errs.append(f"{d.key}: explicit relation cue {w!r} printed")
    groups: dict[str, list[Doc]] = {}
    for d in ds:
        if d.extra["rel"]["group"]:
            groups.setdefault(d.extra["rel"]["group"], []).append(d)
    for g, ms in groups.items():
        roles = {d.extra["rel"]["role"] for d in ms}
        if roles <= {"superseded", "corrected"} and len(ms) > 1:
            order = sorted(ms, key=lambda d: d.records[0].billing_date)
            if order[-1].extra["rel"]["role"] != "corrected" or len({d.records[0].billed_amount for d in ms}) != len(ms):
                errs.append(f"{g}: corrections not ordered by date with distinct amounts")
            if len({vals(d.records[0])[:3] for d in ms}) != 1:
                errs.append(f"{g}: corrections are not the same claim")
        if roles == {"dup"} and len({vals(d.records[0]) for d in ms}) != 1:
            errs.append(f"{g}: copies differ")
        if roles == {"conflict"}:
            a, b = (d.records[0] for d in ms)
            if vals(a)[:3] != vals(b)[:3] or a.billed_amount == b.billed_amount or a.billing_date != b.billing_date:
                errs.append(f"{g}: not a same-date contradiction")
        if roles == {"contract"}:
            a, b = (d.records[0] for d in ms)
            if a.customer_number != b.customer_number or a.target_month != b.target_month or a.contract_number == b.contract_number \
                    or not a.usage_end_date < b.usage_start_date:
                errs.append(f"{g}: not a mid-month contract change")
        if "summary" in roles:
            summ = next(d for d in ms if d.extra["rel"]["role"] == "summary")
            for d in ms:
                role = d.extra["rel"]["role"]
                if role in ("individual", "corrected_line"):
                    row = next(r for r in summ.records if r.customer_number == d.records[0].customer_number)
                    same = (row.billed_amount, row.usage_amount) == (d.records[0].billed_amount, d.records[0].usage_amount)
                    if role == "individual" and same == d.extra["rel"]["mismatch"]:
                        errs.append(f"{d.key}: summary agreement {same} contradicts the mismatch flag")
                    if role == "corrected_line" and same:
                        errs.append(f"{d.key}: the corrected line equals the summary line")
    t1 = [d.records[0] for d in groups["T1"]]
    if len({(r.usage_amount, r.billed_amount) for r in t1}) != 1 or len({r.target_month for r in t1}) != len(t1):
        errs.append("T1: not the same amount in different months")
    a, b = (d.records[0] for d in groups["T2"])
    if a.billed_amount != b.billed_amount or a.customer_number == b.customer_number:
        errs.append("T2: not the same amount at two sites")
    # water meters: every valid bill continues the previous valid month, except the deliberate break
    res_like = {d.key for d in ds if d.extra["rel"]["role"] not in ("superseded",)}
    chains: dict[str, dict[int, list[Doc]]] = {}
    for d in ds:
        if "meter_now" in d.extra and d.key in res_like:
            chains.setdefault(d.records[0].customer_number, {}).setdefault(d.records[0].target_month[1], []).append(d)
        if "meter_now" in d.extra and d.records[0].usage_amount != d.extra["meter_now"] - d.extra["meter_prev"]:
            errs.append(f"{d.key}: usage != meter difference")
    for cno, mm in chains.items():
        for m in MONTHS[1:]:
            if m in mm and m - 1 in mm:
                nows = {x.extra["meter_now"] for x in mm[m - 1] if x.extra["rel"]["role"] != "conflict" or x.key.endswith(f"{m - 1:02d}")}
                prevs = {x.extra["meter_prev"] for x in mm[m]}
                brk = all(any(x.extra["rel"]["group"] == "MB" for x in mm[k]) for k in (m - 1, m))
                if (prevs <= nows) == brk:
                    errs.append(f"meter chain {cno} {m - 1}->{m}: continuous={prevs <= nows}, break expected={brk}")
    return errs


# ====================================================================== main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE.parent))
    ap.add_argument("--seed", type=int, default=20261210)
    a = ap.parse_args()
    out = Path(a.out)
    inp, gt, build_dir = out / "input", out / "ground_truth", HERE / "build"
    for p in (inp, build_dir):
        if p.exists():
            shutil.rmtree(p)
        p.mkdir(parents=True)
    gt.mkdir(parents=True, exist_ok=True)
    ds = build_docs(a.seed)
    names_rng = random.Random(f"{a.seed}:names")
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
        problems += G4B.verify(d, b, vec, final, t)
        e = t["expected"]
        t["printed_records"] = e.pop("records")
        t["printed_totals"] = e.pop("totals")
        t["reference"] = {"status": res[d.key]["status"], "reasons": res[d.key]["reasons"], "related_files": res[d.key]["related"],
                          "kept_record_indices": res[d.key]["keep"],
                          "note": "one valid resolution of the relations; for information only - Test 4f is scored per claim"}
        e.pop("status"); e.pop("accepted_review_reasons")
        t["relation"] = {k: v for k, v in d.extra["rel"].items()}
        t["invoice_number"] = d.extra["invoice_number"]
        truths[d.key] = t
        with fitz.open(final) as doc:
            npages = doc.page_count
        manifest.append({"file_name": names[d.key], "doc_key": d.key, "category": d.category, "document_type": d.utility,
                         "render": d.render["mode"], "pages": npages, "sha256": hashlib.sha256(final.read_bytes()).hexdigest()})
        print(f"{d.key:14s} {d.category:16s} {d.render['mode']:6s} ref={res[d.key]['status']:12s} -> {names[d.key]}", file=sys.stderr)
    problems += checks(ds, names)
    claims, cerr = G4D.claims_for(ds, truths, res, names)
    problems += cerr
    docs_out = sorted(truths.values(), key=lambda t: t["file_name"])
    manifest.sort(key=lambda m: m["file_name"])
    (gt / "ground_truth.json").write_text(json.dumps({"seed": a.seed, "claims": claims, "documents": docs_out}, ensure_ascii=False, indent=1))
    (gt / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1))
    (gt / "verification.json").write_text(json.dumps({"problems": problems}, ensure_ascii=False, indent=1))
    nb = sum(c["action"] == "book" for c in claims)
    renders = {}
    for m in manifest:
        renders[m["render"]] = renders.get(m["render"], 0) + 1
    print(json.dumps({"documents": len(docs_out), "renders": renders, "claims": len(claims), "book": nb, "hold": len(claims) - nb,
                      "book_yen": sum(c["amount"] for c in claims if c["action"] == "book"), "problems": problems},
                     ensure_ascii=False, indent=1))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
