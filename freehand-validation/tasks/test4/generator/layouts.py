"""Layout families for the Test 4 invoices. Every value that carries an answer is drawn with an evidence tag
(see render.Builder.reg); anything drawn without a tag (meter readings, supply-point IDs, past usage, "うち消費税"
reference lines, sub-totals...) is a distractor and never becomes ground truth.

Families (each with per-document style parameters: fonts, colours, label wording, date formats, block placement):
  elec_notice, elec_modern, elec_highv, water_notice, water_table, waste_invoice, waste_manifest,
  multi_elec, multi_water, multi_waste, annual
"""
from __future__ import annotations

from render import Builder, fmt_date, fmt_month, num, yen

UNIT_PRINT = {"kWh": "kWh", "m3": "m³", "kg": "kg", "t": "t"}


def R(d, i, fld, text):
    return (("rec", i), fld, text)


def ALL(d, fld, text, recs=None):
    """Evidence for a value printed once but shared by several records (e.g. a billing date on a summary page)."""
    return [(("rec", i), fld, text) for i in (range(len(d.records)) if recs is None else recs)]


def DOC(fld, text):
    return (("doc",), fld, text)


def IT(i, j, fld, text):
    return (("item", i, j), fld, text)


def TOT(k, fld, text):
    return (("total", k), fld, text)


def unit_txt(d, rec, st):
    return st.get("unit_print", {}).get(rec.usage_unit, UNIT_PRINT[rec.usage_unit])


def issuer_block(b: Builder, d, x, y, st, align="l", size=10):
    f = st.get("font", "G")
    b.text(x, y, d.issuer, size, f, ev=DOC("issuer", d.issuer), align=align)
    b.text(x, y + 4.5, d.issuer_addr, 7, f, align=align)
    b.text(x, y + 8, f"TEL {d.issuer_tel}", 7, f, align=align)
    if d.extra.get("reg_no"):
        b.text(x, y + 11.5, f"登録番号 {d.extra['reg_no']}", 7, f, align=align)


def customer_block(b: Builder, d, x, y, st, honor="御中"):
    f = st.get("font", "G")
    b.text(x, y, d.customer_postal, 8, f)
    b.text(x, y + 4.5, d.customer_addr, 8, f)
    b.text(x, y + 11, f"{d.customer_name}　{honor}", 11.5, f)
    b.line(x, y + 12.5, x + 85, y + 12.5, 0.5)


def items_rows(d, i, rec, st, qty=True):
    rows = []
    for j, it in enumerate(rec.items):
        row = [(it.description, IT(i, j, "description", it.description))]
        if qty:
            row.append(it.rate or "")
        amt = yen(it.amount)
        row.append((amt, IT(i, j, "amount", amt)))
        rows.append(row)
    return rows


# ====================================================================== electricity, notice style
def elec_notice(b: Builder, d, st):
    f, acc = st.get("font", "G"), st.get("accent", (0.1, 0.3, 0.6))
    ds, ms = st.get("date", "kanji"), st.get("month", "kanji")
    rec = d.records[0]
    lab = st.get("labels", {})
    swap = st.get("swap", False)
    b.text(15, 16, st.get("title", "電気ご使用量のお知らせ 兼 ご請求書"), 15, f, acc)
    b.line(15, 19, 195, 19, 1.2, acc)
    if swap:
        issuer_block(b, d, 15, 27, st)
        customer_block(b, d, 110, 27, st)
    else:
        customer_block(b, d, 15, 27, st)
        issuer_block(b, d, 195, 27, st, align="r")
    if rec.billing_date and "billing_date" not in d.omit:
        t = fmt_date(rec.billing_date, ds)
        b.text(195 if not swap else 15, 46, f"{lab.get('billing', '請求日')}　", 9, f, align="r" if not swap else "l")
        bx = 195 if not swap else 15 + b.width(lab.get('billing', '請求日') + "　", 9, f)
        if swap:
            b.text(bx, 46, t, 9, f, ev=ALL(d, "billing_date", t))
        else:
            b.text(195, 50, t, 9, f, ev=ALL(d, "billing_date", t), align="r")
    rows = []
    cn = rec.customer_number
    r1 = [lab.get("customer", "お客様番号"), (cn, R(d, 0, "customer_number", cn)) if cn and "customer_number" not in d.omit else "",
          lab.get("contract", "契約番号"), (rec.contract_number, R(d, 0, "contract_number", rec.contract_number)) if rec.contract_number else "―"]
    rows.append(r1)
    rows.append([lab.get("site", "ご使用場所"), (rec.site_name, R(d, 0, "site_name", rec.site_name)), "ご契約種別", d.extra.get("plan", "")])
    rows.append(["所在地", d.extra.get("site_addr", ""), "供給地点特定番号", d.extra.get("spid", "")])
    if "usage_period" not in d.omit:
        s, e = fmt_date(rec.usage_start_date, ds), fmt_date(rec.usage_end_date, ds)
        per = (f"{s} ～ {e}", [R(d, 0, "usage_start_date", s), R(d, 0, "usage_end_date", e)])
    else:
        per = "―"
    if "target_month" not in d.omit:
        tm = fmt_month(*rec.target_month, ms) + st.get("month_suffix", "分")
        tmc = (tm, R(d, 0, "target_month", fmt_month(*rec.target_month, ms)))
    else:
        tmc = ""
    rows.append(["ご使用期間", per, lab.get("target", "対象年月"), tmc])
    rows.append(["検針日", fmt_date(d.extra["meter_date"], ds), "契約容量", d.extra.get("capacity", "")])
    y = b.table(15, 55, [27, 63, 30, 60], rows, rh=7, size=8.5, f=f,
                grid=(0.55, 0.55, 0.55), zebra=None)
    # usage + amount boxes
    y += 5
    ux, ax = (15, 108) if not st.get("amount_left") else (108, 15)
    b.rect(ux, y, 87, 21, stroke=acc, lw=0.9, radius=2)
    b.text(ux + 3, y + 6, lab.get("usage", "ご使用量"), 9, f, acc)
    if "usage_amount" not in d.omit:
        us = num(rec.usage_amount)
        b.text(ux + 62, y + 16, us, 18, f, ev=R(d, 0, "usage_amount", us), align="r")
        ut = unit_txt(d, rec, st)
        b.text(ux + 64, y + 16, ut, 11, f, ev=R(d, 0, "usage_unit", ut))
    b.rect(ax, y, 87, 21, stroke=acc, fill=(0.97, 0.97, 1.0), lw=0.9, radius=2)
    b.text(ax + 3, y + 6, lab.get("amount", "ご請求金額（税込）"), 9, f, acc)
    am = yen(rec.billed_amount)
    b.text(ax + 70, y + 16, am, 18, f, ev=R(d, 0, "billed_amount", am), align="r")
    b.text(ax + 72, y + 16, "円", 11, f)
    y += 28
    b.text(15, y, "■ 料金内訳", 10, f, acc)
    rows = items_rows(d, 0, rec, st)
    rows.append(["合計", "", (am, R(d, 0, "billed_amount", am))])
    y = b.table(15, y + 3, [75, 62, 43], rows, rh=6.5, size=8.5, f=f, head=["項目", "使用量・単価", "金額（円）"],
                aligns=["l", "r", "r"], head_fill=tuple(min(1, c + 0.62) for c in acc))
    if d.extra.get("tax_ref"):
        b.text(195, y + 5, f"（うち消費税等相当額　{yen(d.extra['tax_ref'])}円）", 8, f, align="r")
    y += 12
    if st.get("dates_box"):
        b.text(15, y, "■ 各種日付のご案内", 10, f, acc)
        rows = [[k, fmt_date(v, ds)] for k, v in st["dates_box"]]
        y = b.table(15, y + 3, [55, 60], rows, rh=6.3, size=8.5, f=f) + 6
    else:
        if d.extra.get("debit_date"):
            b.text(15, y, f"口座振替予定日：{fmt_date(d.extra['debit_date'], ds)}", 9, f)
            y += 5.5
        if d.extra.get("next_meter"):
            b.text(15, y, f"次回検針予定日：{fmt_date(d.extra['next_meter'], ds)}", 9, f)
            y += 5.5
    if d.extra.get("history"):
        y += 4
        b.text(15, y, "■ 過去13か月のご使用量（参考）", 10, f, acc)
        hist = d.extra["history"]
        heads = [fmt_month(yy, mm, "slash")[2:] for (yy, mm), _ in hist]
        vals = [num(v) for _, v in hist]
        w = 180 / len(hist)
        y = b.table(15, y + 3, [w] * len(hist), [vals], rh=6, size=6.8, f=f, head=heads, aligns=["r"] * len(hist))
        b.text(195, y + 4, "単位：kWh", 7, f, align="r")
        y += 6
    for k, line in enumerate(d.extra.get("notes", [])):
        b.text(15, y + 5 + k * 4.5, line, 7.5, f, (0.25, 0.25, 0.25))


# ====================================================================== electricity, modern card style
def elec_modern(b: Builder, d, st):
    f, acc = st.get("font", "G"), st.get("accent", (0.0, 0.55, 0.45))
    ds, ms = st.get("date", "slash"), st.get("month", "kanji")
    rec = d.records[0]
    b.rect(0, 0, 210, 24, stroke=None, fill=acc)
    b.text(15, 11, d.issuer, 12, f, (1, 1, 1), ev=DOC("issuer", d.issuer))
    b.text(15, 18, st.get("title", "ご請求のお知らせ（電気料金）"), 10, f, (1, 1, 1))
    b.text(195, 11, f"{d.issuer_addr}", 7, f, (1, 1, 1), align="r")
    b.text(195, 16, f"お問い合わせ {d.issuer_tel}", 7, f, (1, 1, 1), align="r")
    customer_block(b, d, 15, 34, st, honor="様")
    # amount card
    b.rect(115, 32, 80, 30, stroke=None, fill=(0.95, 0.98, 0.97), radius=3)
    b.text(120, 40, "今月のご請求金額", 9, f, acc)
    am = yen(rec.billed_amount)
    b.text(182, 54, am, 22, f, ev=R(d, 0, "billed_amount", am), align="r")
    b.text(184, 54, "円", 11, f)
    tm = fmt_month(*rec.target_month, ms)
    b.text(120, 60, f"{tm}ご利用分", 8, f, ev=R(d, 0, "target_month", tm))
    # info cards
    y = 70
    cards = [("お客さま番号", rec.customer_number, "customer_number"), ("ご契約番号", rec.contract_number, "contract_number"),
             ("ご利用場所", rec.site_name, "site_name")]
    for k, (lbl, val, fld) in enumerate(cards):
        x = 15 + k * 61
        b.rect(x, y, 58, 17, stroke=(0.75, 0.75, 0.75), radius=2)
        b.text(x + 3, y + 6, lbl, 7.5, f, (0.4, 0.4, 0.4))
        b.text(x + 3, y + 13, val, 10, f, ev=R(d, 0, fld, val))
    y += 24
    s, e = fmt_date(rec.usage_start_date, ds), fmt_date(rec.usage_end_date, ds)
    bd = fmt_date(rec.billing_date, ds)
    lines = [("ご利用期間", f"{s} - {e}", [R(d, 0, "usage_start_date", s), R(d, 0, "usage_end_date", e)]),
             ("ご請求日", bd, R(d, 0, "billing_date", bd)),
             ("お支払期限", fmt_date(d.extra["due_date"], ds), None),
             ("料金プラン", d.extra.get("plan", ""), None)]
    for k, (lbl, val, ev) in enumerate(lines):
        b.text(15, y + k * 7, lbl, 9, f, (0.4, 0.4, 0.4))
        b.text(50, y + k * 7, val, 9, f, ev=ev)
        b.line(15, y + k * 7 + 2.2, 195, y + k * 7 + 2.2, 0.3, (0.8, 0.8, 0.8), dash=(1, 1))
    y += 34
    b.text(15, y, "ご使用量", 9, f, acc)
    us = num(rec.usage_amount)
    b.text(70, y + 10, us, 20, f, ev=R(d, 0, "usage_amount", us), align="r")
    ut = unit_txt(d, rec, st)
    b.text(72, y + 10, ut, 11, f, ev=R(d, 0, "usage_unit", ut))
    b.text(110, y, "前年同月", 8, f, (0.4, 0.4, 0.4))
    b.text(150, y, f"{num(d.extra['last_year'])} {ut}", 9, f)
    y += 20
    b.text(15, y, "ご請求内訳", 10, f, acc)
    y += 3
    for j, it in enumerate(rec.items):
        yy = y + 6 + j * 6.5
        b.text(17, yy, it.description, 9, f, ev=IT(0, j, "description", it.description))
        if it.rate:
            b.text(110, yy, it.rate, 8, f, (0.35, 0.35, 0.35))
        a = yen(it.amount)
        b.text(190, yy, a, 9.5, f, ev=IT(0, j, "amount", a), align="r")
        b.line(15, yy + 2, 195, yy + 2, 0.25, (0.8, 0.8, 0.8), dash=(0.5, 1))
    yy = y + 6 + len(rec.items) * 6.5 + 3
    b.text(17, yy, "合計（税込）", 10, f)
    b.text(190, yy, am, 11, f, ev=R(d, 0, "billed_amount", am), align="r")
    if d.extra.get("tax_ref"):
        b.text(190, yy + 6, f"うち消費税等 {yen(d.extra['tax_ref'])}円", 7.5, f, align="r")
    for k, line in enumerate(d.extra.get("notes", [])):
        b.text(15, 262 + k * 4.5, line, 7.5, f, (0.3, 0.3, 0.3))


# ====================================================================== electricity, high voltage
def elec_highv(b: Builder, d, st):
    f, acc = st.get("font", "M"), (0.2, 0.2, 0.2)
    ds, ms = st.get("date", "reiwa"), st.get("month", "reiwa")
    rec = d.records[0]
    b.text(105, 18, "電気料金請求書（高圧）", 16, f, align="c")
    b.line(65, 20, 145, 20, 0.6)
    customer_block(b, d, 15, 30, st)
    issuer_block(b, d, 195, 30, st, align="r", size=10.5)
    bd = fmt_date(rec.billing_date, ds)
    b.text(195, 48, f"請求書発行日 {bd}", 9, f, ev=R(d, 0, "billing_date", bd), align="r")
    tm = fmt_month(*rec.target_month, ms)
    b.text(15, 52, f"{tm}分の電気料金を下記のとおりご請求申し上げます。", 9, f, ev=R(d, 0, "target_month", tm))
    am = yen(rec.billed_amount)
    b.rect(15, 57, 90, 13, lw=1.0)
    b.text(18, 65.5, "ご請求金額", 10, f)
    b.text(100, 66, f"¥{am}-", 14, f, ev=R(d, 0, "billed_amount", am), align="r")
    rows = [["顧客番号", (rec.customer_number, R(d, 0, "customer_number", rec.customer_number)), "契約番号", (rec.contract_number, R(d, 0, "contract_number", rec.contract_number))],
            ["需要場所", (rec.site_name, R(d, 0, "site_name", rec.site_name)), "契約種別", d.extra["plan"]],
            ["契約電力", f"{d.extra['contract_kw']} kW", "最大需要電力", f"{d.extra['max_kw']} kW"],
            ["力率", f"{d.extra['pf']} %", "計量日", fmt_date(d.extra["meter_date"], ds)]]
    s, e = fmt_date(rec.usage_start_date, ds), fmt_date(rec.usage_end_date, ds)
    rows.append(["使用期間", (f"{s}～{e}", [R(d, 0, "usage_start_date", s), R(d, 0, "usage_end_date", e)]), "", ""])
    y = b.table(15, 76, [26, 64, 28, 62], rows, rh=7, size=8.5, f=f)
    y += 6
    b.text(15, y, "使用電力量内訳", 10, f)
    day, night = d.extra["day_kwh"], d.extra["night_kwh"]
    us = num(rec.usage_amount)
    rows = [["昼間時間帯", num(day), "kWh"], ["夜間時間帯", num(night), "kWh"],
            ["合計使用電力量", (us, R(d, 0, "usage_amount", us)), ("kWh", R(d, 0, "usage_unit", "kWh"))]]
    y = b.table(15, y + 3, [50, 40, 20], rows, rh=6.5, size=9, f=f, aligns=["l", "r", "l"]) + 7
    b.text(15, y, "料金明細", 10, f)
    rows = items_rows(d, 0, rec, st)
    sub = sum(it.amount for it in rec.items if not it.description.startswith("消費税"))
    rows.insert(len(rows) - 1, ["小計", "", yen(sub)])
    rows.append(["合計", "", (am, R(d, 0, "billed_amount", am))])
    b.table(15, y + 3, [70, 70, 40], rows, rh=6.5, size=8.5, f=f, head=["項目", "算定根拠", "金額（円）"], aligns=["l", "l", "r"])
    for k, line in enumerate(d.extra.get("notes", [])):
        b.text(15, 250 + k * 4.5, line, 7.5, f)


# ====================================================================== water, municipal notice
def water_notice(b: Builder, d, st):
    f, acc = st.get("font", "G"), st.get("accent", (0.0, 0.35, 0.65))
    ds, ms = st.get("date", "reiwa"), st.get("month", "reiwa")
    rec = d.records[0]
    lab = st.get("labels", {})
    b.text(105, 17, st.get("title", "水道料金・下水道使用料のお知らせ（請求書）"), 14, f, acc, align="c")
    b.rect(12, 22, 186, 0.8, stroke=None, fill=acc)
    customer_block(b, d, 15, 30, st, honor="様")
    issuer_block(b, d, 195, 30, st, align="r")
    bd = fmt_date(rec.billing_date, ds) if rec.billing_date else None
    if bd and "billing_date" not in d.omit:
        b.text(195, 47, f"{lab.get('billing', '発行日')} {bd}", 8.5, f, ev=R(d, 0, "billing_date", bd), align="r")
    # meter grid
    y = 54
    cells = []
    cn = rec.customer_number
    cells.append((lab.get("customer", "お客さま番号"), cn, R(d, 0, "customer_number", cn)))
    cells.append(("水栓番号", d.extra["tap_no"], None))
    cells.append((lab.get("site", "ご使用場所"), rec.site_name, R(d, 0, "site_name", rec.site_name)))
    if "target_month" not in d.omit:
        tm = fmt_month(*rec.target_month, ms)
        cells.append((lab.get("target", "請求月"), tm + st.get("month_suffix", "分"), R(d, 0, "target_month", tm)))
    else:
        cells.append(("区分", st.get("cycle_label", "定例"), None))
    for k, (lbl, val, ev) in enumerate(cells):
        x, yy = 15 + (k % 2) * 90, y + (k // 2) * 13
        b.rect(x, yy, 88, 12, stroke=acc, lw=0.5)
        b.text(x + 2, yy + 4.5, lbl, 7, f, acc)
        b.text(x + 4, yy + 10, val, 10, f, ev=ev)
    y += 28
    b.text(15, y, "所在地：" + d.extra.get("site_addr", ""), 8, f)
    y += 6
    s, e = fmt_date(rec.usage_start_date, ds), fmt_date(rec.usage_end_date, ds)
    rows = [["検針日", fmt_date(d.extra["meter_date"], ds), "使用期間",
             (f"{s}～{e}", [R(d, 0, "usage_start_date", s), R(d, 0, "usage_end_date", e)])],
            ["今回指針", num(d.extra["meter_now"]), "前回指針", num(d.extra["meter_prev"])]]
    y = b.table(15, y, [24, 50, 24, 82], rows, rh=7, size=8.5, f=f, grid=acc) + 5
    # usage + amount
    b.rect(15, y, 85, 20, stroke=acc, lw=0.8)
    b.text(18, y + 6, st.get("usage_label", "使用水量"), 9, f, acc)
    if "usage_amount" not in d.omit:
        us = num(rec.usage_amount)
        b.text(80, y + 16, us, 18, f, ev=R(d, 0, "usage_amount", us), align="r")
        ut = unit_txt(d, rec, st)
        b.text(82, y + 16, ut, 11, f, ev=R(d, 0, "usage_unit", ut))
    else:
        b.text(80, y + 16, "―", 16, f, align="r")
    b.rect(110, y, 85, 20, stroke=acc, lw=0.8, fill=(0.95, 0.97, 1.0))
    b.text(113, y + 6, "ご請求金額", 9, f, acc)
    am = yen(rec.billed_amount)
    b.text(182, y + 16, am, 18, f, ev=R(d, 0, "billed_amount", am), align="r")
    b.text(184, y + 16, "円", 10, f)
    y += 27
    rows = items_rows(d, 0, rec, st, qty=False)
    rows.append(["合計", (am, R(d, 0, "billed_amount", am))])
    y = b.table(15, y, [120, 60], rows, rh=6.5, size=8.5, f=f, head=["内訳", "金額（円）"], aligns=["l", "r"], grid=acc)
    if d.extra.get("tax_ref"):
        b.text(195, y + 5, f"（うち消費税等相当額 {yen(d.extra['tax_ref'])}円）", 8, f, align="r")
    y += 12
    for k, (lbl, v) in enumerate(st.get("dates_box", [])):
        b.text(15, y + k * 5.5, f"{lbl}：{fmt_date(v, ds)}", 8.5, f)
    y += 5.5 * len(st.get("dates_box", [])) + 3
    for k, line in enumerate(d.extra.get("notes", [])):
        b.text(15, y + k * 4.5, line, 7.5, f, (0.3, 0.3, 0.3))


# ====================================================================== water, table style (mincho)
def water_table(b: Builder, d, st):
    f = st.get("font", "M")
    ds, ms = st.get("date", "kanji"), st.get("month", "kanji")
    rec = d.records[0]
    b.text(15, 18, d.issuer, 11, f, ev=DOC("issuer", d.issuer))
    b.text(15, 23, d.issuer_addr + "　" + d.issuer_tel, 7, f)
    b.text(195, 18, st.get("title", "上下水道料金 請求書"), 15, f, align="r")
    b.line(15, 27, 195, 27, 1.0)
    b.text(15, 37, f"{d.customer_name} 様", 12, f)
    b.text(15, 42, d.customer_addr, 8, f)
    bd = fmt_date(rec.billing_date, ds)
    b.text(195, 37, f"請求日：{bd}", 9, f, ev=R(d, 0, "billing_date", bd), align="r")
    tm = fmt_month(*rec.target_month, ms)
    period_lbl = st.get("period_label", "")
    rows = [["お客様番号", (rec.customer_number, R(d, 0, "customer_number", rec.customer_number))],
            ["施設名", (rec.site_name, R(d, 0, "site_name", rec.site_name))],
            ["対象", (tm + period_lbl, R(d, 0, "target_month", tm)) if not st.get("bimonthly") else st["bimonthly_text"]],
            ["検針区分", st.get("cycle_label", "毎月検針")]]
    s, e = fmt_date(rec.usage_start_date, ds), fmt_date(rec.usage_end_date, ds)
    rows.append(["使用期間", (f"{s} から {e} まで", [R(d, 0, "usage_start_date", s), R(d, 0, "usage_end_date", e)])])
    us = num(rec.usage_amount)
    ut = unit_txt(d, rec, st)
    rows.append(["使用水量", (f"{us} {ut}", [R(d, 0, "usage_amount", us), R(d, 0, "usage_unit", ut)])])
    y = b.table(15, 50, [35, 145], rows, rh=8, size=9.5, f=f, grid=(0, 0, 0)) + 8
    rows = []
    for j, it in enumerate(rec.items):
        rows.append([(it.description, IT(0, j, "description", it.description)), it.rate or "",
                     (yen(it.amount), IT(0, j, "amount", yen(it.amount)))])
    am = yen(rec.billed_amount)
    rows.append(["請求金額合計", "", (am, R(d, 0, "billed_amount", am))])
    y = b.table(15, y, [80, 60, 40], rows, rh=7, size=9, f=f, head=["料金項目", "計算", "金額（円）"],
                aligns=["l", "l", "r"], head_fill=(0.9, 0.9, 0.9))
    if d.extra.get("tax_ref"):
        b.text(195, y + 5, f"上記金額には消費税等 {yen(d.extra['tax_ref'])} 円が含まれています。", 8, f, align="r")
    for k, line in enumerate(d.extra.get("notes", [])):
        b.text(15, y + 14 + k * 5, line, 8, f)


# ====================================================================== waste, standard invoice
def waste_invoice(b: Builder, d, st):
    f = st.get("font", "G")
    ds = st.get("date", "slash")
    rec = d.records[0]
    b.text(105, 20, "請　求　書", 18, f, align="c")
    b.line(80, 23, 130, 23, 0.8)
    customer_block(b, d, 15, 32, st)
    issuer_block(b, d, 195, 32, st, align="r")
    if "billing_date" not in d.omit:
        bd = fmt_date(rec.billing_date, ds)
        b.text(195, 54, f"請求日　{bd}", 9, f, ev=R(d, 0, "billing_date", bd), align="r")
    no = d.extra.get("invoice_no")
    b.text(195, 59, f"請求書番号　{no}", 8, f, align="r")
    b.text(15, 54, "下記のとおりご請求申し上げます。", 9, f)
    am = yen(rec.billed_amount)
    b.rect(15, 58, 95, 12, lw=1.0)
    b.text(18, 66, "ご請求金額（税込）", 9.5, f)
    b.text(106, 66.5, f"¥{am}", 14, f, ev=R(d, 0, "billed_amount", am), align="r")
    rows = [[st.get("customer_label", "顧客コード"), (rec.customer_number, R(d, 0, "customer_number", rec.customer_number)),
             "契約番号", (rec.contract_number, R(d, 0, "contract_number", rec.contract_number))],
            ["排出事業場", (rec.site_name, R(d, 0, "site_name", rec.site_name)), "", ""]]
    if "target_month" not in d.omit:
        tm = fmt_month(*rec.target_month, st.get("month", "kanji"))
        rows.append([st.get("target_label", "対象月"), (tm + st.get("month_suffix", "分"), R(d, 0, "target_month", tm)), "", ""])
    s, e = fmt_date(rec.usage_start_date, ds), fmt_date(rec.usage_end_date, ds)
    rows.append([st.get("period_label", "作業期間"), (f"{s}～{e}", [R(d, 0, "usage_start_date", s), R(d, 0, "usage_end_date", e)]), "", ""])
    y = b.table(15, 75, [25, 80, 22, 53], rows, rh=7, size=8.5, f=f) + 6
    rows = []
    for j, it in enumerate(rec.items):
        rows.append([it.date_text or "", (it.description, IT(0, j, "description", it.description)),
                     num(it.qty, 1 if it.qty and it.qty % 1 else 0) if it.qty is not None else "", it.qty_unit or "",
                     it.rate or "", (yen(it.amount), IT(0, j, "amount", yen(it.amount)))])
    sub = sum(it.amount for it in rec.items if it.description != "消費税（10%）")
    tax_row_idx = next((k for k, it in enumerate(rec.items) if it.description == "消費税（10%）"), None)
    if tax_row_idx is not None:  # print the tax row after the sub-total, as invoices do
        tax_row = rows.pop(tax_row_idx)
        rows.append(["", "小計", "", "", "", yen(sub)])
        rows.append(tax_row)
    rows.append(["", "合計", "", "", "", (am, R(d, 0, "billed_amount", am))])
    y = b.table(15, y, [20, 62, 22, 14, 28, 34], rows, rh=6.4, size=8.2, f=f,
                head=["日付", "品名", "数量", "単位", "単価", "金額"], aligns=["c", "l", "r", "c", "r", "r"])
    y += 5
    us = num(rec.usage_amount, 1 if rec.usage_amount % 1 else 0)
    ut = unit_txt(d, rec, st)
    b.text(15, y + 2, st.get("usage_label", "収集量合計"), 9, f)
    b.text(60, y + 2, us, 10, f, ev=R(d, 0, "usage_amount", us), align="r")
    b.text(61.5, y + 2, ut, 9, f, ev=R(d, 0, "usage_unit", ut))
    y += 10
    for k, (lbl, v) in enumerate(st.get("dates_box", [])):
        b.text(15, y + k * 5.2, f"{lbl}：{fmt_date(v, ds)}", 8.5, f)
    y += 5.2 * len(st.get("dates_box", [])) + 4
    b.text(15, y, f"お振込先：{d.extra.get('bank', '')}", 8, f)
    for k, line in enumerate(d.extra.get("notes", [])):
        b.text(15, y + 5 + k * 4.5, line, 7.5, f, (0.3, 0.3, 0.3))


# ====================================================================== waste, manifest-like grid (for a scan)
def waste_manifest(b: Builder, d, st):
    f = st.get("font", "M")
    ds = st.get("date", "dot")
    rec = d.records[0]
    b.rect(10, 10, 190, 277, lw=1.2)
    b.text(105, 22, st.get("title", "廃棄物収集運搬・処分 委託料金明細書"), 14, f, align="c")
    b.text(20, 34, f"{d.customer_name}　殿", 11, f)
    b.text(190, 34, d.issuer, 10, f, ev=DOC("issuer", d.issuer), align="r")
    b.text(190, 39, d.issuer_addr, 7, f, align="r")
    b.text(190, 43, f"TEL {d.issuer_tel}　許可番号 {d.extra['permit']}", 7, f, align="r")
    bd, tm = fmt_date(rec.billing_date, ds), fmt_month(*rec.target_month, st.get("month", "kanji"))
    s, e = fmt_date(rec.usage_start_date, ds), fmt_date(rec.usage_end_date, ds)
    rows = [["お客様番号", (rec.customer_number, R(d, 0, "customer_number", rec.customer_number)), "発行日", (bd, R(d, 0, "billing_date", bd))],
            ["契約番号", (rec.contract_number, R(d, 0, "contract_number", rec.contract_number)), "対象年月", (tm, R(d, 0, "target_month", tm))],
            ["排出場所", (rec.site_name, R(d, 0, "site_name", rec.site_name)), "収集期間", (f"{s}-{e}", [R(d, 0, "usage_start_date", s), R(d, 0, "usage_end_date", e)])]]
    y = b.table(20, 50, [24, 61, 22, 63], rows, rh=8, size=8.6, f=f, grid=(0, 0, 0), head_fill=None) + 8
    rows = []
    for j, it in enumerate(rec.items):
        rows.append([it.date_text or "", (it.description, IT(0, j, "description", it.description)),
                     num(it.qty) if it.qty is not None else "", it.qty_unit or "", it.rate or "",
                     (yen(it.amount), IT(0, j, "amount", yen(it.amount)))])
    y = b.table(20, y, [20, 55, 22, 12, 28, 33], rows, rh=7, size=8.5, f=f, head=["収集日", "区分", "数量", "単位", "単価", "金額(円)"],
                aligns=["c", "l", "r", "c", "r", "r"], grid=(0, 0, 0)) + 6
    us, ut, am = num(rec.usage_amount), unit_txt(d, rec, st), yen(rec.billed_amount)
    rows = [["総重量", (us, R(d, 0, "usage_amount", us)), (ut, R(d, 0, "usage_unit", ut))],
            ["税抜金額", yen(d.extra["subtotal"]), "円"],
            ["ご請求額(税込)", (am, R(d, 0, "billed_amount", am)), "円"]]
    b.table(100, y, [40, 40, 10], rows, rh=8, size=9.5, f=f, aligns=["l", "r", "l"], grid=(0, 0, 0))
    for k, line in enumerate(d.extra.get("notes", [])):
        b.text(20, 250 + k * 5, line, 8, f)


# ====================================================================== multi-site electricity (summary + detail pages)
def multi_elec(b: Builder, d, st):
    f, acc = st.get("font", "G"), st.get("accent", (0.45, 0.15, 0.15))
    ds, ms = st.get("date", "kanji"), st.get("month", "kanji")
    r0 = d.records[0]
    b.text(15, 18, st.get("title", "電気料金ご請求書（総括）"), 16, f, acc)
    b.line(15, 21, 195, 21, 1.0, acc)
    customer_block(b, d, 15, 30, st)
    issuer_block(b, d, 195, 30, st, align="r")
    bd = fmt_date(r0.billing_date, ds)
    b.text(195, 48, f"ご請求日 {bd}", 9, f, ev=ALL(d, "billing_date", bd), align="r")
    cn = r0.customer_number
    b.text(15, 52, "お客様番号", 9, f)
    b.text(40, 52, cn, 10, f, ev=ALL(d, "customer_number", cn))
    tm = fmt_month(*r0.target_month, ms)
    b.text(110, 52, f"対象年月　{tm}分", 10, f, ev=ALL(d, "target_month", tm))
    rows = []
    for i, r in enumerate(d.records):
        us, am = num(r.usage_amount), yen(r.billed_amount)
        rows.append([(r.site_name, R(d, i, "site_name", r.site_name)), (r.contract_number, R(d, i, "contract_number", r.contract_number)),
                     r.extra.get("plan", ""), (us, R(d, i, "usage_amount", us)), (am, R(d, i, "billed_amount", am))])
    T = d.totals[0]
    rows.append([(T.label, TOT(0, "label", T.label)), "", "", (num(T.usage_amount), TOT(0, "usage_amount", num(T.usage_amount))),
                 (yen(T.amount), TOT(0, "amount", yen(T.amount)))])
    y = b.table(15, 60, [42, 38, 34, 30, 36], rows, rh=7.5, size=8.8, f=f,
                head=["拠点名", "契約番号", "契約種別", "使用量(kWh)", "請求金額(円)"], aligns=["l", "l", "l", "r", "r"],
                head_fill=tuple(min(1, c + 0.55) for c in acc))
    # the unit appears in the column header on this page
    b.reg(ALL(d, "usage_unit", "kWh"))
    b.text(15, y + 8, "※各拠点の明細は次ページ以降をご覧ください。お支払いは合計金額にて承ります。", 8, f)
    b.text(15, y + 14, f"口座振替予定日：{fmt_date(d.extra['debit_date'], ds)}", 8.5, f)
    pages = st.get("pages")  # list of lists of record indices per detail page
    for recs in pages:
        b.new_page()
        b.text(15, 16, "ご使用明細", 13, f, acc)
        b.text(195, 16, d.issuer, 8, f, align="r")
        y = 26
        for i in recs:
            r = d.records[i]
            b.rect(15, y - 5, 180, 8, stroke=None, fill=tuple(min(1, c + 0.6) for c in acc))
            b.text(17, y, f"拠点名：{r.site_name}", 10, f, ev=R(d, i, "site_name", r.site_name))
            b.text(120, y, f"契約番号：{r.contract_number}", 9, f, ev=R(d, i, "contract_number", r.contract_number))
            s, e = fmt_date(r.usage_start_date, ds), fmt_date(r.usage_end_date, ds)
            us = num(r.usage_amount)
            rows = [["供給地点特定番号", r.extra.get("spid", ""), "契約種別", r.extra.get("plan", "")],
                    ["ご使用期間", (f"{s}～{e}", [R(d, i, "usage_start_date", s), R(d, i, "usage_end_date", e)]),
                     "ご使用量", (f"{us} kWh", [R(d, i, "usage_amount", us), R(d, i, "usage_unit", "kWh")])],
                    ["所在地", r.extra.get("addr", ""), "契約容量", r.extra.get("capacity", "")]]
            y = b.table(15, y + 5, [30, 70, 22, 58], rows, rh=6.8, size=8.2, f=f) + 3
            rows = items_rows(d, i, r, st)
            am = yen(r.billed_amount)
            rows.append(["拠点小計（税込）", "", (am, R(d, i, "billed_amount", am))])
            y = b.table(15, y, [80, 60, 40], rows, rh=6.2, size=8.2, f=f, head=["項目", "単価・数量", "金額（円）"], aligns=["l", "r", "r"])
            if r.extra.get("tax_ref"):
                b.text(195, y + 4, f"（うち消費税等相当額 {yen(r.extra['tax_ref'])}円）", 7.5, f, align="r")
            y += 14


# ====================================================================== multi-site water (one site per page, own customer numbers)
def multi_water(b: Builder, d, st):
    f, acc = st.get("font", "G"), (0.1, 0.45, 0.7)
    ds, ms = st.get("date", "reiwa"), st.get("month", "reiwa")
    for i, r in enumerate(d.records):
        if i:
            b.new_page()
        b.text(15, 17, "上下水道料金 請求明細（複数栓一括請求）", 13, f, acc)
        b.text(195, 17, f"{i + 1} / {len(d.records)}", 8, f, align="r")
        b.line(15, 20, 195, 20, 0.8, acc)
        issuer_block(b, d, 195, 27, st, align="r")
        b.text(15, 28, f"{d.customer_name} 様", 11, f)
        bd = fmt_date(r.billing_date, ds)
        b.text(15, 34, f"発行日　{bd}", 9, f, ev=R(d, i, "billing_date", bd))
        tm = fmt_month(*r.target_month, ms)
        s, e = fmt_date(r.usage_start_date, ds), fmt_date(r.usage_end_date, ds)
        us, ut, am = num(r.usage_amount), unit_txt(d, r, st), yen(r.billed_amount)
        rows = [["お客さま番号", (r.customer_number, R(d, i, "customer_number", r.customer_number))],
                ["ご使用場所", (r.site_name, R(d, i, "site_name", r.site_name))],
                ["所在地", r.extra["addr"]],
                ["請求月", (tm + "分", R(d, i, "target_month", tm))],
                ["使用期間", (f"{s}～{e}", [R(d, i, "usage_start_date", s), R(d, i, "usage_end_date", e)])],
                ["今回指針 / 前回指針", f"{num(r.extra['meter_now'])} / {num(r.extra['meter_prev'])}"],
                ["使用水量", (f"{us}{ut}", [R(d, i, "usage_amount", us), R(d, i, "usage_unit", ut)])]]
        y = b.table(15, 50, [45, 135], rows, rh=7.5, size=9, f=f, grid=acc) + 6
        rows = items_rows(d, i, r, st, qty=False)
        rows.append(["小計（この水栓）", (am, R(d, i, "billed_amount", am))])
        y = b.table(15, y, [130, 50], rows, rh=7, size=9, f=f, head=["内訳", "金額（円）"], aligns=["l", "r"], grid=acc)
        if r.extra.get("tax_ref"):
            b.text(195, y + 5, f"（うち消費税等相当額 {yen(r.extra['tax_ref'])}円）", 8, f, align="r")
    T = d.totals[0]
    b.rect(110, 215, 85, 16, stroke=acc, lw=1.0)
    b.text(113, 222, T.label, 9, f, ev=TOT(0, "label", T.label))
    b.text(190, 228, f"{yen(T.amount)} 円", 13, f, ev=TOT(0, "amount", yen(T.amount)), align="r")
    b.text(15, 240, f"口座振替日：{fmt_date(d.extra['debit_date'], ds)}（合計金額を一括して振り替えます）", 8.5, f)


# ====================================================================== multi-site waste (summary page + detail page)
def multi_waste(b: Builder, d, st):
    f = st.get("font", "M")
    ds = st.get("date", "slash")
    r0 = d.records[0]
    b.text(105, 18, "請求書（拠点別集計）", 16, f, align="c")
    customer_block(b, d, 15, 30, st)
    issuer_block(b, d, 195, 30, st, align="r")
    bd = fmt_date(r0.billing_date, ds)
    b.text(195, 50, f"請求日 {bd}", 9, f, ev=ALL(d, "billing_date", bd), align="r")
    rows = [["お客様番号", (r0.customer_number, ALL(d, "customer_number", r0.customer_number)),
             "対象年月", (fmt_month(*r0.target_month, "kanji") + "分", ALL(d, "target_month", fmt_month(*r0.target_month, "kanji")))],
            ["契約番号", (r0.contract_number, ALL(d, "contract_number", r0.contract_number)), "収集期間",
             (f"{fmt_date(r0.usage_start_date, ds)}～{fmt_date(r0.usage_end_date, ds)}",
              ALL(d, "usage_start_date", fmt_date(r0.usage_start_date, ds)) + ALL(d, "usage_end_date", fmt_date(r0.usage_end_date, ds)))]]
    y = b.table(15, 56, [25, 65, 25, 65], rows, rh=7.5, size=8.6, f=f) + 8
    rows = []
    for i, r in enumerate(d.records):
        us, am = num(r.usage_amount), yen(r.billed_amount)
        rows.append([(r.site_name, R(d, i, "site_name", r.site_name)), (us, R(d, i, "usage_amount", us)),
                     yen(r.extra["subtotal"]), yen(r.extra["tax"]), (am, R(d, i, "billed_amount", am))])
    T = d.totals[0]
    rows.append([(T.label, TOT(0, "label", T.label)), (num(T.usage_amount), TOT(0, "usage_amount", num(T.usage_amount))),
                 "", "", (yen(T.amount), TOT(0, "amount", yen(T.amount)))])
    y = b.table(15, y, [55, 30, 32, 28, 35], rows, rh=7.5, size=8.8, f=f,
                head=["排出拠点", "収集量(kg)", "税抜金額", "消費税", "税込金額"], aligns=["l", "r", "r", "r", "r"])
    b.reg(ALL(d, "usage_unit", "kg"))
    b.text(15, y + 8, f"お支払期限：{fmt_date(d.extra['due_date'], ds)}　お振込先：{d.extra['bank']}", 8.5, f)
    b.new_page()
    b.text(15, 16, "拠点別 収集明細", 13, f)
    y = 24
    for i, r in enumerate(d.records):
        b.text(15, y + 4, f"【{r.site_name}】", 10, f, ev=R(d, i, "site_name", r.site_name))
        rows = []
        for j, it in enumerate(r.items):
            rows.append([it.date_text or "", (it.description, IT(i, j, "description", it.description)),
                         num(it.qty) if it.qty is not None else "", it.qty_unit or "", it.rate or "",
                         (yen(it.amount), IT(i, j, "amount", yen(it.amount)))])
        rows.append(["", "拠点計（税込）", "", "", "", (yen(r.billed_amount), R(d, i, "billed_amount", yen(r.billed_amount)))])
        y = b.table(15, y + 6, [20, 60, 22, 12, 30, 36], rows, rh=6.2, size=8, f=f,
                    head=["日付", "品名", "数量", "単位", "単価", "金額"], aligns=["c", "l", "r", "c", "r", "r"]) + 8


# ====================================================================== annual summary (12 monthly rows + aggregate rows)
def annual(b: Builder, d, st):
    f, acc = st.get("font", "G"), st.get("accent", (0.15, 0.4, 0.25))
    r0 = d.records[0]
    b.text(105, 18, st["title"], 14, f, acc, align="c")
    customer_block(b, d, 15, 30, st, honor=st.get("honor", "御中"))
    issuer_block(b, d, 195, 30, st, align="r")
    b.text(195, 48, f"作成日 {fmt_date(d.extra['created'], 'kanji')}", 8.5, f, align="r")
    rows = [[st.get("customer_label", "お客様番号"), (r0.customer_number, ALL(d, "customer_number", r0.customer_number)),
             st.get("site_label", "ご使用場所"), (r0.site_name, ALL(d, "site_name", r0.site_name))]]
    if r0.contract_number:
        rows.append(["契約番号", (r0.contract_number, ALL(d, "contract_number", r0.contract_number)), "対象期間", d.extra["span"]])
    y = b.table(15, 55, [25, 60, 25, 70], rows, rh=7.5, size=8.8, f=f) + 8
    unit = UNIT_PRINT[r0.usage_unit]
    heads = st["heads"]
    rows = []
    for i, r in enumerate(d.records):
        mt = fmt_month(*r.target_month, st.get("month", "kanji"))
        us, am = num(r.usage_amount, st.get("usage_dec", 0)), yen(r.billed_amount)
        row = [(mt, R(d, i, "target_month", mt))]
        if st.get("extra_col"):
            row.append(r.extra[st["extra_col"]])
        row += [(us, R(d, i, "usage_amount", us)), (am, R(d, i, "billed_amount", am))]
        rows.append(row)
    for k, T in enumerate(d.totals):
        row = [(T.label, TOT(k, "label", T.label))]
        if st.get("extra_col"):
            row.append(T.extra.get(st["extra_col"], ""))
        row += [(num(T.usage_amount, st.get("usage_dec", 0)), TOT(k, "usage_amount", num(T.usage_amount, st.get("usage_dec", 0)))),
                (yen(T.amount), TOT(k, "amount", yen(T.amount)))]
        rows.append(row)
    widths = st["widths"]
    y = b.table(15, y, widths, rows, rh=7, size=9, f=f, head=heads, aligns=["c"] + ["r"] * (len(widths) - 1),
                head_fill=tuple(min(1, c + 0.6) for c in acc), zebra=(0.97, 0.97, 0.97))
    b.reg(ALL(d, "usage_unit", unit))
    for k, line in enumerate(d.extra.get("notes", [])):
        b.text(15, y + 8 + k * 5, line, 8, f)


LAYOUTS = {fn.__name__: fn for fn in [elec_notice, elec_modern, elec_highv, water_notice, water_table, waste_invoice,
                                       waste_manifest, multi_elec, multi_water, multi_waste, annual]}
