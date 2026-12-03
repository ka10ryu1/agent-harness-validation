"""CSV 請求書の顧客別・月別集計。"""

import csv
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from os import PathLike

__all__ = ["CsvFormatError", "Issue", "Summary", "aggregate_csv"]

_FIELDS = ("invoice_id", "customer_id", "invoice_date", "amount")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_AMOUNT = re.compile(r"(-?)([0-9]{1,18})(?:\.([0-9]{1,2}))?")


class CsvFormatError(ValueError):
    """列定義または CSV 構文に問題があり、集計できない。"""


@dataclass(frozen=True)
class Issue:
    line: int  # レコード先頭の物理行番号（1 始まり）
    code: str
    field: str | None = None


@dataclass
class Summary:
    totals: dict[tuple[str, str], Decimal]
    accepted_rows: int
    issues: list[Issue]


def _to_minor_units(match: re.Match[str]) -> int:
    sign, whole, fraction = match.groups()
    value = int(whole) * 100 + int((fraction or "").ljust(2, "0"))
    return -value if sign else value


def _to_decimal(value: int) -> Decimal:
    whole, fraction = divmod(abs(value), 100)
    return Decimal(f"{'-' if value < 0 else ''}{whole}.{fraction:02d}")


def aggregate_csv(path: str | PathLike[str]) -> Summary:
    """UTF-8 CSV を読み、(顧客 ID, YYYY-MM) 別の合計と除外理由を返す。"""
    seen: dict[str, tuple[str, date, int]] = {}
    totals: defaultdict[tuple[str, str], int] = defaultdict(int)
    issues: list[Issue] = []

    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        try:
            header = next(reader, [])
            if sorted(header) != sorted(_FIELDS):
                raise CsvFormatError(f"ヘッダーには {', '.join(_FIELDS)} が各1列必要です")

            while True:
                line = reader.line_num + 1
                row = next(reader, None)
                if row is None:
                    break
                if not row:  # 空の物理行
                    continue
                if len(row) != len(header):
                    issues.append(Issue(line, "column_count"))
                    continue
                values = dict(zip(header, (cell.strip() for cell in row)))
                missing = next((key for key in _FIELDS if not values[key]), None)
                if missing:
                    issues.append(Issue(line, "missing", missing))
                    continue

                raw_date = values["invoice_date"]
                try:
                    if not _DATE.fullmatch(raw_date):
                        raise ValueError
                    day = date.fromisoformat(raw_date)
                except ValueError:
                    issues.append(Issue(line, "invalid_date", "invoice_date"))
                    continue
                match = _AMOUNT.fullmatch(values["amount"])
                if not match:
                    issues.append(Issue(line, "invalid_amount", "amount"))
                    continue
                amount = _to_minor_units(match)
                invoice_id, customer = values["invoice_id"], values["customer_id"]
                record = (customer, day, amount)
                if invoice_id in seen:
                    code = "duplicate" if seen[invoice_id] == record else "conflict"
                    issues.append(Issue(line, code, "invoice_id"))
                    continue
                seen[invoice_id] = record
                month = day.isoformat()[:7]
                totals[customer, month] += amount
        except csv.Error as exc:
            raise CsvFormatError(f"CSV 構文エラー (行 {reader.line_num}): {exc}") from exc

    return Summary({key: _to_decimal(value) for key, value in totals.items()}, len(seen), issues)
