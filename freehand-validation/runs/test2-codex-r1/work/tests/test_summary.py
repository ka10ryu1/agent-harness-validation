import csv
from decimal import Decimal, localcontext

import pytest

from invoice_summary import InvoiceCSVError, RowIssue, summarize_csv


HEADER = ["invoice_id", "customer_id", "invoice_date", "amount"]


@pytest.fixture
def make_csv(tmp_path):
    def write(rows, header=HEADER):
        path = tmp_path / "請求.csv"
        with path.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow(header)
            writer.writerows(rows)
        return path
    return write


def test_totals_by_customer_and_calendar_month(make_csv):
    path = make_csv([
        ["01", "顧客,A", "2024-02-29", "0.10"],
        ["02", "顧客,A", "2024-02-01", "0.20"],
        ["03", "B", "2024-02-29", "18"],
        ["04", "顧客,A", "2024-03-01", "-7.01"],
        ["05", "顧客,A", "2025-02-28", "2"],
    ])
    result = summarize_csv(path)
    assert result.issues == []
    assert result.totals == {
        ("顧客,A", "2024-02"): Decimal("0.30"),
        ("B", "2024-02"): Decimal("18.00"),
        ("顧客,A", "2024-03"): Decimal("-7.01"),
        ("顧客,A", "2025-02"): Decimal("2.00"),
    }


def test_normalized_duplicate_and_distinct_ids(make_csv):
    result = summarize_csv(make_csv([
        [" 01 ", " A", "2024-04-01 ", "+10.0"],
        ["1", "A", "2024-04-01", "10"],
        ["01", "A ", "2024-04-01", "10.00"],
    ]))
    assert result.totals == {("A", "2024-04"): Decimal("20")}
    assert result.issues == [RowIssue(4, "duplicate", "invoice_id")]


def test_conflict_excludes_every_copy(make_csv):
    result = summarize_csv(make_csv([
        ["X", "A", "2024-05-01", "1"],
        ["X", "A", "2024-05-01", "1"],
        ["X", "A", "2024-05-01", "2"],
        ["Y", "A", "2024-05-01", "3"],
    ]))
    assert result.totals == {("A", "2024-05"): Decimal(3)}
    assert result.issues == [RowIssue(i, "conflicting_id", "invoice_id") for i in (2, 3, 4)]


@pytest.mark.parametrize("field", HEADER)
def test_missing_value(make_csv, field):
    row = ["1", "A", "2024-03-01", "10"]
    row[HEADER.index(field)] = "  "
    result = summarize_csv(make_csv([row]))
    assert result.totals == {}
    assert result.issues == [RowIssue(2, "missing_value", field)]


@pytest.mark.parametrize("value", ["2023-02-29", "2024-13-01", "20240229", "2024-W09-4", "2024-2-9"])
def test_invalid_date_does_not_reserve_id(make_csv, value):
    result = summarize_csv(make_csv([
        ["X", "A", value, "1"], ["X", "A", "2024-02-29", "2"],
    ]))
    assert result.totals == {("A", "2024-02"): Decimal(2)}
    assert result.issues == [RowIssue(2, "invalid_date", "invoice_date")]


@pytest.mark.parametrize("value", ["NaN", "inf", "1e3", "2.001", "1,000", "1000000000000000000"])
def test_invalid_amount(make_csv, value):
    result = summarize_csv(make_csv([["1", "A", "2024-01-01", value]]))
    assert result.totals == {}
    assert result.issues == [RowIssue(2, "invalid_amount", "amount")]


def test_exact_large_total(make_csv):
    path = make_csv([[i, "A", "2024-02-01", "999999999999999999.99"] for i in range(2)])
    with localcontext() as context:
        context.prec = 3
        value = summarize_csv(path).totals[("A", "2024-02")]
    assert isinstance(value, Decimal)
    assert value.as_tuple() == Decimal("1999999999999999999.98").as_tuple()


def test_headers_and_csv_record_lines(make_csv):
    result = summarize_csv(make_csv([
        ["0", "2024-01-01", "north\nsouth", "1"], [],
        ["1", "2024-02-01"], ["2", "2024-02-01", "A", "2", "extra"],
    ], header=list(reversed(HEADER))))
    assert result.totals == {("north\nsouth", "2024-01"): Decimal("0.00")}
    assert result.issues == [RowIssue(5, "column_count"), RowIssue(6, "column_count")]


@pytest.mark.parametrize("header", [HEADER[:-1], HEADER + ["amount"], HEADER[:-1] + ["currency"]])
def test_invalid_header(make_csv, header):
    with pytest.raises(InvoiceCSVError):
        summarize_csv(make_csv([], header))


def test_empty_file_and_header_only(make_csv):
    path = make_csv([])
    result = summarize_csv(path)
    assert result.totals == {} and result.issues == []
    path.write_bytes(b"")
    with pytest.raises(InvoiceCSVError):
        summarize_csv(path)


def test_malformed_quoting(make_csv):
    path = make_csv([["1", "A", "2024-01-01", "20"]])
    with path.open("a", encoding="utf-8") as stream:
        stream.write('2,"unclosed')
    with pytest.raises(InvoiceCSVError, match="line 3"):
        summarize_csv(path)


def test_subunit_credit_and_zero_balance(make_csv):
    result = summarize_csv(make_csv([
        ["1", "A", "2024-05-01", "-0.01"],
        ["2", "B", "2024-05-01", "1.20"],
        ["3", "B", "2024-05-02", "-1.20"],
    ]))
    assert result.issues == []
    assert result.totals == {("A", "2024-05"): Decimal("-0.01"), ("B", "2024-05"): Decimal("0.00")}


@pytest.mark.parametrize("customer, issued", [("B", "2024-05-01"), ("A", "2024-05-02")])
def test_conflict_followed_by_original(make_csv, customer, issued):
    original = ["X", "A", "2024-05-01", "5"]
    result = summarize_csv(make_csv([original, ["X", customer, issued, "5"], original]))
    assert result.totals == {}
    assert result.issues == [RowIssue(i, "conflicting_id", "invoice_id") for i in (2, 3, 4)]


def test_mixed_issues_in_physical_start_line_order(make_csv):
    original = ["X", "A", "2024-01-01", "4.20"]
    result = summarize_csv(make_csv([original, original, ["bad", "two\nlines"], ["", "", "", ""]]))
    assert result.totals == {("A", "2024-01"): Decimal("4.20")}
    assert result.issues == [
        RowIssue(3, "duplicate", "invoice_id"),
        RowIssue(4, "column_count"),
        RowIssue(6, "missing_value", "invoice_id"),
    ]
