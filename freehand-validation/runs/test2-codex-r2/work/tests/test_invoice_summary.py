import csv

import pytest

from invoice_summary import InvoiceCSVError, RowIssue, summarize_csv


HEADER = ("invoice_id", "customer_id", "invoice_date", "amount")
BASE = ("I01", "C01", "2024-02-29", "1200")


@pytest.fixture
def invoice_file(tmp_path):
    def write(*rows, header=HEADER, encoding="utf-8"):
        path = tmp_path / "請求書.csv"
        with path.open("w", encoding=encoding, newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(header)
            writer.writerows(rows)
        return path

    return write


def test_totals_by_customer_and_year_month(invoice_file):
    result = summarize_csv(invoice_file(
        BASE,
        ("I02", "C01", "2024-02-01", "-200"),
        ("I03", "C02", "2024-02-29", "0"),
        ("I04", "C01", "2024-03-01", "70"),
        ("I05", "C01", "2023-02-28", "80"),
    ))
    assert result.totals == {
        ("C01", "2024-02"): 1000, ("C02", "2024-02"): 0,
        ("C01", "2024-03"): 70, ("C01", "2023-02"): 80,
    }
    assert result.issues == []


def test_normalized_duplicates(invoice_file):
    result = summarize_csv(invoice_file(BASE, (" I01", "C01 ", "2024-02-29", "+01200")))
    assert result.totals == {("C01", "2024-02"): 1200}
    assert result.issues == [RowIssue(3, "duplicate", "invoice_id")]


def test_conflict_excludes_entire_group(invoice_file):
    result = summarize_csv(invoice_file(BASE, BASE, (*BASE[:3], "999")))
    assert result.totals == {}
    assert result.issues == [RowIssue(line, "conflict", "invoice_id") for line in (2, 3, 4)]


@pytest.mark.parametrize("index", range(4))
def test_missing_field(invoice_file, index):
    row = list(BASE)
    row[index] = "  "
    result = summarize_csv(invoice_file(row, BASE))
    assert result.totals == {("C01", "2024-02"): 1200}
    assert result.issues == [RowIssue(2, "missing", HEADER[index])]


@pytest.mark.parametrize("value", ["2023-02-29", "2024-04-31", "2024-13-01", "31/01/2024"])
def test_invalid_date(invoice_file, value):
    result = summarize_csv(invoice_file((BASE[0], BASE[1], value, BASE[3])))
    assert result.totals == {}
    assert result.issues == [RowIssue(2, "invalid_date", "invoice_date")]


@pytest.mark.parametrize("value", ["12.5", "1,000", "NaN", "2e3", "１２", "1" * 19])
def test_invalid_amount(invoice_file, value):
    result = summarize_csv(invoice_file((*BASE[:3], value)))
    assert result.totals == {}
    assert result.issues == [RowIssue(2, "invalid_amount", "amount")]


def test_bad_width_blank_lines_and_physical_line_numbers(invoice_file):
    result = summarize_csv(invoice_file(
        (), ("I01", "商事,\n本店", "2025-01-01", "12"), ("I02",), (*BASE, "extra"),
    ))
    assert result.totals == {("商事,\n本店", "2025-01"): 12}
    assert result.issues == [RowIssue(5, "column_count"), RowIssue(6, "column_count")]


def test_reordered_header_and_bom(invoice_file):
    result = summarize_csv(invoice_file(BASE[::-1], header=HEADER[::-1], encoding="utf-8-sig"))
    assert result.totals == {("C01", "2024-02"): 1200}
    assert result.issues == []


@pytest.mark.parametrize("header", [HEADER[:-1], (*HEADER, "note"), (*HEADER[:-1], "invoice_id")])
def test_invalid_header(invoice_file, header):
    with pytest.raises(InvoiceCSVError):
        summarize_csv(invoice_file(header=header))


def test_malformed_csv_fails_whole_file(invoice_file):
    path = invoice_file(BASE)
    with path.open("a", encoding="utf-8") as stream:
        stream.write('"unclosed')
    with pytest.raises(InvoiceCSVError, match="line 3"):
        summarize_csv(path)


def test_empty_inputs(invoice_file):
    path = invoice_file()
    assert summarize_csv(path).totals == {}
    path.write_bytes(b"")
    with pytest.raises(InvoiceCSVError):
        summarize_csv(path)


def test_large_amount_is_exact_even_when_month_exceeds_18_digits(invoice_file):
    path = invoice_file(
        (*BASE[:3], "999999999999999999"),
        ("I02", *BASE[1:3], "2"),
    )
    result = summarize_csv(path)
    assert result.totals == {("C01", "2024-02"): 1_000_000_000_000_000_001}
    assert result.issues == []


@pytest.mark.parametrize("customer,day", [("C02", BASE[2]), (BASE[1], "2024-02-28")])
def test_conflict_when_only_customer_or_day_differs(invoice_file, customer, day):
    result = summarize_csv(invoice_file(
        BASE, (BASE[0], customer, day, BASE[3]), ("I02", *BASE[1:]),
    ))
    assert result.totals == {("C01", "2024-02"): 1200}
    assert result.issues == [RowIssue(line, "conflict", "invoice_id") for line in (2, 3)]


def test_compact_date_is_rejected(invoice_file):
    result = summarize_csv(invoice_file((BASE[0], BASE[1], "20240229", BASE[3])))
    assert result.totals == {}
    assert result.issues == [RowIssue(2, "invalid_date", "invoice_date")]


def test_reports_in_input_order_across_error_types(invoice_file):
    result = summarize_csv(invoice_file(
        BASE, BASE, ("I02", "C02", "2024-03-01", "7"), ("I03", "", "", ""),
        ("I02", "C02", "2024-03-01", "9"),
    ))
    assert result.totals == {("C01", "2024-02"): 1200}
    assert result.issues == [
        RowIssue(3, "duplicate", "invoice_id"),
        RowIssue(4, "conflict", "invoice_id"),
        RowIssue(5, "missing", "customer_id"),
        RowIssue(6, "conflict", "invoice_id"),
    ]
