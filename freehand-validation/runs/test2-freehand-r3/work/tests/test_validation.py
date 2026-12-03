import csv
from decimal import Decimal, localcontext
from itertools import permutations

import pytest

from invoice_summary import CsvFormatError, summarize_csv

HEADER = ["invoice_id", "customer_id", "invoice_date", "amount"]
ROW = ["x", "A", "2024-01-01", "10"]


@pytest.fixture
def summarize(tmp_path):
    def read(*rows, header=HEADER):
        path = tmp_path / "input.csv"
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(header)
            writer.writerows(rows)
        return summarize_csv(path)
    return read


@pytest.mark.parametrize("index,new", [(1, "B"), (2, "2024-01-02"), (3, "11")])
def test_conflict_excludes_all_versions_in_any_order(summarize, index, new):
    changed = ROW.copy()
    changed[index] = new
    other = ["y", "A", "2024-01-01", "0.09"]
    for order in set(permutations((tuple(ROW), tuple(changed), tuple(ROW)))):
        report = summarize(*order, other)
        assert report.totals == {("A", "2024-01"): Decimal("0.09")}
        assert [i.code for i in report.issues] == [
            "duplicate" if order[0] == order[1] else "conflict", "conflict"
        ]
        assert all("first line=2" in i.detail for i in report.issues)


def test_normalized_duplicates_bom_quoted_fields_reordered_columns(summarize):
    report = summarize([" A,Inc. ", "001", " 1.2 ", "2024-12-31"],
                       ["A,Inc.", " 001 ", "1.20", "2024-12-31"],
                       ["A,Inc.", "1", "-0.1", "2024-12-01"],
                       ["A,Inc.", "2", "0", "2025-12-31"],
                       header=["customer_id", "invoice_id", "amount", "invoice_date"])
    assert report.totals == {("A,Inc.", "2024-12"): Decimal("1.10"),
                             ("A,Inc.", "2025-12"): Decimal("0.00")}
    assert [(i.line, i.code) for i in report.issues] == [(3, "duplicate")]


def test_exact_large_total_independent_of_context(summarize):
    with localcontext() as ctx:
        ctx.prec = 3
        report = summarize(["1", "A", "2024-01-01", "9999999999999999.99"],
                           ["2", "A", "2024-01-31", "0.02"])
    value = report.totals["A", "2024-01"]
    assert isinstance(value, Decimal)
    assert str(value) == "10000000000000000.01"


@pytest.mark.parametrize("index,bad,code", [
    *((n, " \t", "missing") for n in range(4)),
    *((2, d, "invalid_date") for d in ("20240101", "0000-01-01", "2024-04-31", "2024-1-1")),
    *((3, a, "invalid_amount") for a in ("NaN", "Infinity", "1e2", "1.001", "1,000", "1.", "9" * 17)),
])
def test_invalid_row_does_not_reserve_id(summarize, index, bad, code):
    invalid = ROW.copy()
    invalid[index] = bad
    report = summarize(invalid, ROW)
    assert report.totals == {("A", "2024-01"): Decimal("10.00")}
    assert [(i.line, i.code) for i in report.issues] == [(2, code)]


def test_column_counts_and_physical_line_numbers(summarize):
    report = summarize([], ["1", "North\nDept", "2024-01-01", "1"], ROW[:3], ROW + ["!"])
    assert [(i.line, i.code) for i in report.issues] == [(5, "column_count"), (6, "column_count")]
    assert report.totals == {("North\nDept", "2024-01"): Decimal("1.00")}


@pytest.mark.parametrize("header", [[], HEADER[:-1], HEADER + ["extra"], HEADER + ["amount"]])
def test_reject_bad_schema(summarize, header):
    with pytest.raises(CsvFormatError):
        summarize(header=header)


@pytest.mark.parametrize("content", [b"", b"\xff", b'invoice_id,customer_id,invoice_date,amount\n"open'])
def test_reject_unreadable_file(tmp_path, content):
    path = tmp_path / "bad.csv"
    path.write_bytes(content)
    with pytest.raises(CsvFormatError):
        summarize_csv(path)


def test_header_only(summarize):
    report = summarize()
    assert not report.issues and not report.totals
