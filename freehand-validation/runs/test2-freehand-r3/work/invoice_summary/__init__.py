"""Invoice CSV validation and monthly totals; see README for the file contract."""

import csv
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from os import PathLike

__all__ = ["CsvFormatError", "Issue", "Summary", "summarize_csv"]

_FIELDS = {"invoice_id", "customer_id", "invoice_date", "amount"}
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_AMOUNT = re.compile(r"(-?)([0-9]{1,16})(?:\.([0-9]{1,2}))?")


class CsvFormatError(ValueError):
    """File cannot be interpreted safely. No partial result is returned."""


@dataclass(frozen=True)
class Issue:
    line: int  # Physical start line of the CSV record, 1-based.
    code: str
    detail: str


@dataclass
class Summary:
    totals: dict[tuple[str, str], Decimal]
    issues: list[Issue]


@dataclass(frozen=True)
class _Invoice:
    customer: str
    day: date
    cents: int


def _money(cents: int) -> Decimal:
    # Construct from text, not by Decimal arithmetic under the caller's context.
    whole, fraction = divmod(abs(cents), 100)
    return Decimal(f"{'-' if cents < 0 else ''}{whole}.{fraction:02d}")


def summarize_csv(path: str | PathLike[str]) -> Summary:
    """Read a UTF-8 file. Count each consistent, valid invoice ID once."""
    seen: dict[str, tuple[int, _Invoice]] = {}
    conflicts: set[str] = set()
    issues: list[Issue] = []
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        try:
            header = next(reader, [])
            if len(header) != len(_FIELDS) or set(header) != _FIELDS:
                raise CsvFormatError("Expected columns: " + ", ".join(sorted(_FIELDS)))
            while True:
                line = reader.line_num + 1
                row = next(reader, None)
                if row is None:
                    break
                if not row:
                    continue
                if len(row) != len(header):
                    issues.append(Issue(line, "column_count", f"got {len(row)} columns"))
                    continue
                fields = dict(zip(header, (s.strip() for s in row)))
                missing = [key for key, value in fields.items() if not value]
                if missing:
                    issues.append(Issue(line, "missing", ", ".join(missing)))
                    continue
                raw_date = fields["invoice_date"]
                try:
                    if not _DATE.fullmatch(raw_date):
                        raise ValueError
                    day = date.fromisoformat(raw_date)
                except ValueError:
                    issues.append(Issue(line, "invalid_date", raw_date))
                    continue
                amount = _AMOUNT.fullmatch(fields["amount"])
                if amount is None:
                    issues.append(Issue(line, "invalid_amount", fields["amount"]))
                    continue
                sign, whole, frac = amount.groups()
                cents = int(whole) * 100 + int((frac or "").ljust(2, "0"))
                invoice = _Invoice(fields["customer_id"], day, -cents if sign else cents)
                key = fields["invoice_id"]
                if key not in seen:
                    seen[key] = (line, invoice)
                    continue
                first, original = seen[key]
                if invoice == original and key not in conflicts:
                    code = "duplicate"
                else:
                    conflicts.add(key)
                    code = "conflict"
                issues.append(Issue(line, code, f"invoice_id={key}; first line={first}"))
        except (csv.Error, UnicodeDecodeError) as exc:
            raise CsvFormatError(f"Cannot read invoice CSV: {exc}") from exc

    totals: dict[tuple[str, str], int] = {}
    for key, (_, invoice) in seen.items():
        if key in conflicts:
            continue
        group = (invoice.customer, invoice.day.isoformat()[:7])
        totals[group] = totals.get(group, 0) + invoice.cents
    return Summary({group: _money(value) for group, value in totals.items()}, issues)
