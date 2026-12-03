"""請求書CSVを読み、顧客ID・請求年月ごとの円建て合計を返す。"""

import csv
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Literal


class InvoiceCSVError(ValueError):
    """ヘッダーまたはCSVの構文に問題があり、集計できなかった。"""


IssueCode = Literal[
    "column_count", "missing", "invalid_date", "invalid_amount", "duplicate", "conflict"
]


@dataclass(frozen=True)
class RowIssue:
    line: int
    code: IssueCode
    field: str | None = None


@dataclass
class Summary:
    totals: dict[tuple[str, str], int]
    issues: list[RowIssue]


@dataclass(frozen=True)
class _Invoice:
    customer_id: str
    invoice_date: date
    amount: int


_COLUMNS = ("invoice_id", "customer_id", "invoice_date", "amount")


def _parse(line: int, fields: dict[str, str]) -> _Invoice | RowIssue:
    for column in _COLUMNS:
        if not fields[column]:
            return RowIssue(line, "missing", column)

    raw_date = fields["invoice_date"]
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw_date):
        return RowIssue(line, "invalid_date", "invoice_date")
    try:
        invoice_date = date.fromisoformat(raw_date)
    except ValueError:
        return RowIssue(line, "invalid_date", "invoice_date")

    raw_amount = fields["amount"]
    if not re.fullmatch(r"[+-]?[0-9]{1,18}", raw_amount):
        return RowIssue(line, "invalid_amount", "amount")
    return _Invoice(fields["customer_id"], invoice_date, int(raw_amount))


def summarize_csv(path: str | Path) -> Summary:
    """UTF-8のCSVを集計する。totals のキーは (顧客ID, 'YYYY-MM')。"""
    groups: dict[str, list[tuple[int, _Invoice]]] = defaultdict(list)
    issues: list[RowIssue] = []

    with open(path, encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        try:
            header = [cell.strip() for cell in next(reader, [])]
            if len(header) != len(_COLUMNS) or set(header) != set(_COLUMNS):
                raise InvoiceCSVError(f"Expected columns {', '.join(_COLUMNS)}. Got {header!r}")
            while True:
                line = reader.line_num + 1
                row = next(reader, None)
                if row is None:
                    break
                if not row:
                    continue
                if len(row) != len(header):
                    issues.append(RowIssue(line, "column_count"))
                    continue
                fields = dict(zip(header, (cell.strip() for cell in row), strict=True))
                parsed = _parse(line, fields)
                if isinstance(parsed, RowIssue):
                    issues.append(parsed)
                else:
                    groups[fields["invoice_id"]].append((line, parsed))
        except csv.Error as exc:
            raise InvoiceCSVError(f"CSV error near line {reader.line_num}: {exc}") from exc

    totals: dict[tuple[str, str], int] = defaultdict(int)
    for entries in groups.values():
        first = entries[0][1]
        if any(invoice != first for _, invoice in entries):
            issues.extend(RowIssue(line, "conflict", "invoice_id") for line, _ in entries)
            continue
        key = (first.customer_id, first.invoice_date.isoformat()[:7])
        totals[key] += first.amount
        issues.extend(RowIssue(line, "duplicate", "invoice_id") for line, _ in entries[1:])
    return Summary(dict(totals), sorted(issues, key=lambda issue: issue.line))
