from decimal import Decimal

from invoice_summary import summarize_csv


def test_monthly_summary(tmp_path):
    path = tmp_path / "invoices.csv"
    path.write_text(
        "invoice_id,customer_id,invoice_date,amount\n"
        "1,A,2024-02-01,12.50\n"
        "2,A,2024-02-29,1.25\n"
        "1,A,2024-02-01,12.50\n"
        "3,B,2024-02-29,8\n"
        "4,A,2024-03-01,3\n"
        "5,,2024-03-01,9\n"
        "6,A,2023-02-29,1\n", encoding="utf-8"
    )
    summary = summarize_csv(path)
    assert summary.totals == {
        ("A", "2024-02"): Decimal("13.75"), ("B", "2024-02"): Decimal("8"),
        ("A", "2024-03"): Decimal("3"),
    }
    assert [(i.line, i.code) for i in summary.issues] == [
        (4, "duplicate"), (7, "missing"), (8, "invalid_date")
    ]
