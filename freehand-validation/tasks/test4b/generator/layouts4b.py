"""Test 4b layout families (added to Test 4's): same evidence-registration discipline as tasks/test4/generator/layouts.py
(a value becomes ground truth only if it is drawn with an evidence tag).

  dense_sites    landscape list of many sites in small type (16-22 rows), optionally split over pages with page sub-totals
  long_waste     a waste invoice whose 30-45 line items run over 2-3 pages ("頁計" / "前頁より繰越" rows are not items)
  multi_confuse  multi-site electricity bill with look-alike site names and customer numbers; the detail pages are in a
                 different order from the summary table
"""
from __future__ import annotations

from layouts import ALL, IT, R, TOT, customer_block, issuer_block, items_rows, unit_txt
from render import Builder, fmt_date, fmt_month, num, yen


# ====================================================================== dense multi-site list (landscape)
def dense_sites(b: Builder, d, st):
    f, acc = st.get("font", "G"), st.get("accent", (0.15, 0.3, 0.5))
    ds, ms = st.get("date", "kanji"), st.get("month", "kanji")
    r0 = d.records[0]
    elec = d.utility == "electricity"
    X1 = 282
    b.text(15, 15, st.get("title", "電気料金ご請求書（拠点別一覧）" if elec else "上下水道料金 請求明細（施設別一覧）"), 14, f, acc)
    b.line(15, 18, X1, 18, 1.0, acc)
    customer_block(b, d, 15, 25, st)
    issuer_block(b, d, X1, 25, st, align="r")
    bd = fmt_date(r0.billing_date, ds)
    b.text(X1, 44, f"{st.get('billing_label', 'ご請求日')} {bd}", 8.5, f, ev=ALL(d, "billing_date", bd), align="r")
    tm = fmt_month(*r0.target_month, ms)
    b.text(15, 46, f"{st.get('target_label', '対象年月')}　{tm}{st.get('month_suffix', '分')}", 9, f, ev=ALL(d, "target_month", tm))
    s, e = fmt_date(r0.usage_start_date, ds), fmt_date(r0.usage_end_date, ds)
    b.text(95, 46, f"ご使用期間　{s}～{e}（全拠点共通）", 9, f, ev=ALL(d, "usage_start_date", s) + ALL(d, "usage_end_date", e))
    if elec:
        head = ["No.", "拠点名", "お客様番号", "契約番号", "供給地点特定番号", "契約種別", "契約容量", "使用量(kWh)", "請求金額(円)"]
        widths = [9, 50, 28, 30, 52, 22, 20, 26, 30]
        unit_head = "kWh"
    else:
        head = ["No.", "施設名", "お客さま番号", "水栓番号", "口径", "前回指針", "今回指針", "使用水量(m³)", "請求金額(円)"]
        widths = [9, 58, 32, 28, 16, 28, 28, 30, 38]
        unit_head = "m³"
    aligns = ["c", "l", "l", "l", "l" if elec else "c", "l" if elec else "r", "r", "r", "r"]

    def row(i, r):
        us, am = num(r.usage_amount), yen(r.billed_amount)
        cells = [str(i + 1), (r.site_name, R(d, i, "site_name", r.site_name)),
                 (r.customer_number, R(d, i, "customer_number", r.customer_number))]
        if elec:
            cells += [(r.contract_number, R(d, i, "contract_number", r.contract_number)), r.extra["spid"], r.extra["plan"],
                      r.extra["capacity"]]
        else:
            cells += [r.extra["tap_no"], f"{r.extra['dia']}mm", num(r.extra["meter_prev"]), num(r.extra["meter_now"])]
        return cells + [(us, R(d, i, "usage_amount", us)), (am, R(d, i, "billed_amount", am))]

    chunks, k = [], 0
    for n in st["per_page"]:
        chunks.append(list(range(k, k + n)))
        k += n
    assert k == len(d.records), (k, len(d.records))
    y = 52
    for p, idx in enumerate(chunks):
        if p:
            b.new_page()
            b.text(15, 14, f"{st.get('title_short', '拠点別一覧')}（続き）　{d.customer_name} 御中", 10, f, acc)
            b.text(X1, 14, f"{p + 1} / {len(chunks)}", 8, f, align="r")
            y = 20
        rows = [row(i, d.records[i]) for i in idx]
        last = p == len(chunks) - 1
        if not last:
            pu = sum(d.records[i].usage_amount for i in idx)
            pa = sum(d.records[i].billed_amount for i in idx)
            rows.append(["", "頁計（このページ）", "", "", "", "", "", num(pu), yen(pa)])
        else:
            T = d.totals[0]
            rows.append(["", (T.label, TOT(0, "label", T.label)), "", "", "", "", "",
                         (num(T.usage_amount), TOT(0, "usage_amount", num(T.usage_amount))), (yen(T.amount), TOT(0, "amount", yen(T.amount)))])
        y = b.table(15, y, widths, rows, rh=st.get("rh", 5.4), size=st.get("size", 6.6), f=f, head=head, aligns=aligns,
                    head_fill=tuple(min(1, c + 0.6) for c in acc), zebra=(0.96, 0.96, 0.96), lw=0.25)
        b.reg(ALL(d, "usage_unit", unit_head))   # the unit is in the column header, printed on every page
        if not last:
            b.text(X1, y + 4, "次頁へ続く", 7.5, f, align="r")
    y += 6
    for k2, line in enumerate(d.extra.get("notes", [])):
        b.text(15, y + k2 * 4.2, line, 7.2, f, (0.25, 0.25, 0.25))


# ====================================================================== waste invoice with items over several pages
def long_waste(b: Builder, d, st):
    f = st.get("font", "G")
    ds = st.get("date", "slash")
    rec = d.records[0]
    no = d.extra["invoice_no"]
    b.text(105, 20, "請　求　書", 18, f, align="c")
    b.line(80, 23, 130, 23, 0.8)
    customer_block(b, d, 15, 32, st)
    issuer_block(b, d, 195, 32, st, align="r")
    bd = fmt_date(rec.billing_date, ds)
    b.text(195, 54, f"請求日　{bd}", 9, f, ev=R(d, 0, "billing_date", bd), align="r")
    b.text(195, 59, f"請求書番号　{no}", 8, f, align="r")
    b.text(15, 54, "下記のとおりご請求申し上げます。", 9, f)
    am = yen(rec.billed_amount)
    b.rect(15, 58, 95, 12, lw=1.0)
    b.text(18, 66, "ご請求金額（税込）", 9.5, f)
    b.text(106, 66.5, f"¥{am}", 14, f, ev=R(d, 0, "billed_amount", am), align="r")
    tm = fmt_month(*rec.target_month, st.get("month", "kanji"))
    s, e = fmt_date(rec.usage_start_date, ds), fmt_date(rec.usage_end_date, ds)
    rows = [[st.get("customer_label", "顧客コード"), (rec.customer_number, R(d, 0, "customer_number", rec.customer_number)),
             "契約番号", (rec.contract_number, R(d, 0, "contract_number", rec.contract_number))],
            ["排出事業場", (rec.site_name, R(d, 0, "site_name", rec.site_name)), "対象月", (tm + "分", R(d, 0, "target_month", tm))],
            ["収集期間", (f"{s}～{e}", [R(d, 0, "usage_start_date", s), R(d, 0, "usage_end_date", e)]), "", ""]]
    y = b.table(15, 75, [25, 80, 22, 53], rows, rh=7, size=8.5, f=f) + 6
    head = ["日付", "品名", "数量", "単位", "単価", "金額"]
    widths, aligns = [18, 64, 22, 14, 28, 34], ["c", "l", "r", "c", "r", "r"]
    tax_j = next(j for j, it in enumerate(rec.items) if it.description.startswith("消費税"))
    body = [j for j in range(len(rec.items)) if j != tax_j]

    def item_row(j):
        it = rec.items[j]
        return [it.date_text or "", (it.description, IT(0, j, "description", it.description)),
                num(it.qty, 1 if it.qty and it.qty % 1 else 0) if it.qty is not None else "", it.qty_unit or "",
                it.rate or "", (yen(it.amount), IT(0, j, "amount", yen(it.amount)))]

    chunks, k = [], 0
    for n in st["chunks"]:
        chunks.append(body[k:k + n])
        k += n
    assert k == len(body), (k, len(body))
    carried = 0
    for p, js in enumerate(chunks):
        if p:
            b.new_page()
            b.text(15, 16, f"請求書（続き）　請求書番号 {no}", 10, f)
            b.text(195, 16, f"{p + 1} / {len(chunks)} 頁", 8, f, align="r")
            y = 24
        rows = [["", "前頁より繰越", "", "", "", yen(carried)]] if p else []
        rows += [item_row(j) for j in js]
        page_sum = sum(rec.items[j].amount for j in js)
        carried += page_sum
        if p < len(chunks) - 1:
            rows.append(["", "頁計", "", "", "", yen(page_sum)])
            y = b.table(15, y, widths, rows, rh=st.get("rh", 6.0), size=7.8, f=f, head=head, aligns=aligns)
            b.text(195, y + 5, "次頁へ続く →", 8, f, align="r")
        else:
            rows.append(["", "小計（税抜）", "", "", "", yen(carried)])
            rows.append(item_row(tax_j))
            rows.append(["", "合計（税込）", "", "", "", (am, R(d, 0, "billed_amount", am))])
            y = b.table(15, y, widths, rows, rh=st.get("rh", 6.0), size=7.8, f=f, head=head, aligns=aligns)
    y += 7
    us = num(rec.usage_amount, 1 if rec.usage_amount % 1 else 0)
    ut = unit_txt(d, rec, st)
    b.text(15, y, "収集量合計", 9, f)
    b.text(62, y, us, 10, f, ev=R(d, 0, "usage_amount", us), align="r")
    b.text(63.5, y, ut, 9, f, ev=R(d, 0, "usage_unit", ut))
    b.text(15, y + 6, f"お振込先：{d.extra['bank']}", 8, f)
    for k2, line in enumerate(d.extra.get("notes", [])):
        b.text(15, y + 12 + k2 * 4.5, line, 7.5, f, (0.3, 0.3, 0.3))


# ====================================================================== multi-site electricity with look-alike names / numbers
def multi_confuse(b: Builder, d, st):
    f, acc = st.get("font", "G"), st.get("accent", (0.3, 0.2, 0.45))
    ds, ms = st.get("date", "reiwa"), st.get("month", "reiwa")
    r0 = d.records[0]
    b.text(15, 18, "電気料金ご請求書（総括表）", 16, f, acc)
    b.line(15, 21, 195, 21, 1.0, acc)
    customer_block(b, d, 15, 30, st)
    issuer_block(b, d, 195, 30, st, align="r")
    bd = fmt_date(r0.billing_date, ds)
    b.text(195, 48, f"ご請求日 {bd}", 9, f, ev=ALL(d, "billing_date", bd), align="r")
    tm = fmt_month(*r0.target_month, ms)
    b.text(15, 52, f"対象年月　{tm}分", 10, f, ev=ALL(d, "target_month", tm))
    rows = []
    for i, r in enumerate(d.records):
        us, am = num(r.usage_amount), yen(r.billed_amount)
        rows.append([(r.site_name, R(d, i, "site_name", r.site_name)), (r.customer_number, R(d, i, "customer_number", r.customer_number)),
                     (r.contract_number, R(d, i, "contract_number", r.contract_number)), (us, R(d, i, "usage_amount", us)),
                     (am, R(d, i, "billed_amount", am))])
    T = d.totals[0]
    rows.append([(T.label, TOT(0, "label", T.label)), "", "", (num(T.usage_amount), TOT(0, "usage_amount", num(T.usage_amount))),
                 (yen(T.amount), TOT(0, "amount", yen(T.amount)))])
    y = b.table(15, 60, [48, 32, 36, 30, 34], rows, rh=7.5, size=8.8, f=f,
                head=["ご使用場所", "お客様番号", "契約番号", "使用量(kWh)", "請求金額(円)"], aligns=["l", "l", "l", "r", "r"],
                head_fill=tuple(min(1, c + 0.55) for c in acc))
    b.reg(ALL(d, "usage_unit", "kWh"))
    b.text(15, y + 8, "※ 拠点別の明細は次ページ以降をご覧ください（掲載順は検針ルート順です）。", 8, f)
    b.text(15, y + 14, f"口座振替予定日：{fmt_date(d.extra['debit_date'], ds)}", 8.5, f)
    for recs in st["pages"]:
        b.new_page()
        b.text(15, 16, "ご使用明細（拠点別）", 13, f, acc)
        b.text(195, 16, d.issuer, 8, f, align="r")
        y = 26
        for i in recs:
            r = d.records[i]
            b.rect(15, y - 5, 180, 8, stroke=None, fill=tuple(min(1, c + 0.6) for c in acc))
            b.text(17, y, f"ご使用場所：{r.site_name}", 10, f, ev=R(d, i, "site_name", r.site_name))
            b.text(118, y, f"お客様番号：{r.customer_number}", 9, f, ev=R(d, i, "customer_number", r.customer_number))
            s, e = fmt_date(r.usage_start_date, ds), fmt_date(r.usage_end_date, ds)
            us = num(r.usage_amount)
            rows = [["契約番号", (r.contract_number, R(d, i, "contract_number", r.contract_number)), "契約種別", r.extra["plan"]],
                    ["ご使用期間", (f"{s}～{e}", [R(d, i, "usage_start_date", s), R(d, i, "usage_end_date", e)]),
                     "ご使用量", (f"{us} kWh", [R(d, i, "usage_amount", us), R(d, i, "usage_unit", "kWh")])],
                    ["所在地", r.extra["addr"], "供給地点特定番号", r.extra["spid"]]]
            y = b.table(15, y + 5, [24, 76, 26, 54], rows, rh=6.8, size=8.0, f=f) + 3
            rows = items_rows(d, i, r, st)
            am = yen(r.billed_amount)
            rows.append(["拠点小計（税込）", "", (am, R(d, i, "billed_amount", am))])
            y = b.table(15, y, [80, 60, 40], rows, rh=6.0, size=8.0, f=f, head=["項目", "単価・数量", "金額（円）"], aligns=["l", "r", "r"])
            if r.extra.get("tax_ref"):
                b.text(195, y + 4, f"（うち消費税等相当額 {yen(r.extra['tax_ref'])}円）", 7.5, f, align="r")
            y += 14


LAYOUTS4B = {fn.__name__: fn for fn in [dense_sites, long_waste, multi_confuse]}
