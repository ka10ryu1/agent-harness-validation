"""Read invoice CSV files and total valid invoices by customer and month."""

import csv
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path


class InvoiceCSVError(ValueError):
    """The input file cannot be interpreted as an invoice CSV."""


@dataclass(frozen=True)
class RowIssue:
    """Physical starting line of the rejected record, reason, and affected field."""

    line: int
    code: str
    field: str | None = None


@dataclass
class Summary:
    totals: dict[tuple[str, str], Decimal]
    issues: list[RowIssue]


@dataclass(frozen=True)
class _Invoice:
    customer: str
    issued: date
    cents: int


@dataclass
class _Group:
    first: _Invoice
    lines: list[int]
    conflict: bool = False


_FIELDS = ("invoice_id", "customer_id", "invoice_date", "amount")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_AMOUNT = re.compile(r"[+-]?[0-9]{1,18}(?:\.[0-9]{1,2})?")


def _parse_row(row: dict[str, str], line: int) -> _Invoice | RowIssue:
    for field in _FIELDS:
        if not row[field]:
            return RowIssue(line, "missing_value", field)

    raw_date = row["invoice_date"]
    if not _DATE.fullmatch(raw_date):
        return RowIssue(line, "invalid_date", "invoice_date")
    try:
        issued = date.fromisoformat(raw_date)
    except ValueError:
        return RowIssue(line, "invalid_date", "invoice_date")

    amount = row["amount"]
    if not _AMOUNT.fullmatch(amount):
        return RowIssue(line, "invalid_amount", "amount")
    whole, _, fraction = amount.partition(".")
    cents = int(whole + fraction.ljust(2, "0"))
    return _Invoice(row["customer_id"], issued, cents)


def _money(cents: int) -> Decimal:
    units, fraction = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return Decimal(f"{sign}{units}.{fraction:02d}")


def summarize_csv(path: str | Path) -> Summary:
    """Aggregate a UTF-8 invoice CSV. See the README for the validation contract."""
    groups: dict[str, _Group] = {}
    issues: list[RowIssue] = []
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        try:
            header = [name.strip() for name in next(reader, [])]
            if len(header) != len(_FIELDS) or set(header) != set(_FIELDS):
                raise InvoiceCSVError(f"Expected exactly these columns: {', '.join(_FIELDS)}")
            while True:
                line = reader.line_num + 1
                values = next(reader, None)
                if values is None:
                    break
                if not values:
                    continue
                if len(values) != len(header):
                    issues.append(RowIssue(line, "column_count"))
                    continue
                row = dict(zip(header, (value.strip() for value in values)))
                invoice = _parse_row(row, line)
                if isinstance(invoice, RowIssue):
                    issues.append(invoice)
                    continue

                invoice_id = row["invoice_id"]
                if invoice_id in groups:
                    group = groups[invoice_id]
                    group.lines.append(line)
                    if invoice != group.first:
                        group.conflict = True
                else:
                    groups[invoice_id] = _Group(invoice, [line])
        except csv.Error as exc:
            raise InvoiceCSVError(f"CSV error near line {reader.line_num}: {exc}") from exc

    sums: dict[tuple[str, str], int] = {}
    for group in groups.values():
        if group.conflict:
            issues.extend(RowIssue(line, "conflicting_id", "invoice_id") for line in group.lines)
            continue
        issues.extend(RowIssue(line, "duplicate", "invoice_id") for line in group.lines[1:])
        invoice = group.first
        key = (invoice.customer, invoice.issued.isoformat()[:7])
        sums[key] = sums.get(key, 0) + invoice.cents
    totals = {key: _money(cents) for key, cents in sums.items()}
    return Summary(totals, sorted(issues, key=lambda issue: issue.line))
