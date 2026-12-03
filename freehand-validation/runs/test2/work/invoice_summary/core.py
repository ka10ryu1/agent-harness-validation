import csv
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from os import PathLike


class CsvFormatError(ValueError):
    """File-level error: the CSV cannot be aggregated reliably."""


@dataclass(frozen=True)
class Issue:
    line: int  # first physical line of the record (1-based)
    code: str
    detail: str


@dataclass
class Summary:
    totals: dict[tuple[str, str], Decimal]
    accepted: int
    issues: list[Issue]


_FIELDS = ("invoice_id", "customer_id", "invoice_date", "amount")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_AMOUNT = re.compile(r"([+-]?)([0-9]{1,18})(?:\.([0-9]{1,2}))?")


def _amount_in_cents(text: str) -> int:
    match = _AMOUNT.fullmatch(text)
    if not match:
        raise ValueError(text)
    sign, whole, fraction = match.groups()
    cents = 100 * int(whole) + int((fraction or '').ljust(2, '0'))
    return -cents if sign == '-' else cents


def _decimal_amount(cents: int) -> Decimal:
    whole, fraction = divmod(abs(cents), 100)
    return Decimal(f"{'-' if cents < 0 else ''}{whole}.{fraction:02d}")


def aggregate_csv(path: str | PathLike[str]) -> Summary:
    """Read a UTF-8 CSV. Keep the first valid record per invoice ID.

    Return totals keyed by (customer_id, YYYY-MM) and one issue per skipped
    nonblank record. Invalid headers, encoding or CSV syntax abort the file.
    """
    totals: dict[tuple[str, str], int] = {}
    seen: dict[str, tuple[str, date, int]] = {}
    issues: list[Issue] = []
    try:
        with open(path, encoding='utf-8-sig', newline='') as stream:
            reader = csv.reader(stream, strict=True)
            header = [field.strip() for field in next(reader, [])]
            if sorted(header) != sorted(_FIELDS):
                raise CsvFormatError(f'Expected columns {_FIELDS}, got {header}')

            while True:
                line = reader.line_num + 1
                row = next(reader, None)
                if row is None:
                    break
                if not row:  # empty physical record
                    continue
                if len(row) != len(header):
                    issues.append(Issue(line, 'column_count', f'{len(row)} columns'))
                    continue
                fields = dict(zip(header, (v.strip() for v in row)))
                missing = [name for name in _FIELDS if not fields[name]]
                if missing:
                    issues.append(Issue(line, 'missing_value', ', '.join(missing)))
                    continue
                invoice_id, customer, raw_date, amount = (fields[k] for k in _FIELDS)
                try:
                    if not _DATE.fullmatch(raw_date):
                        raise ValueError(raw_date)
                    day = date.fromisoformat(raw_date)
                except ValueError:
                    issues.append(Issue(line, 'invalid_date', raw_date))
                    continue
                try:
                    cents = _amount_in_cents(amount)
                except ValueError:
                    issues.append(Issue(line, 'invalid_amount', amount))
                    continue

                record = (customer, day, cents)
                if invoice_id in seen:
                    code = 'duplicate' if record == seen[invoice_id] else 'conflict'
                    issues.append(Issue(line, code, invoice_id))
                    continue
                seen[invoice_id] = record
                key = (customer, day.isoformat()[:7])
                totals[key] = totals.get(key, 0) + cents
    except csv.Error as exc:
        raise CsvFormatError(f'CSV error at line {reader.line_num}: {exc}') from exc
    except UnicodeDecodeError as exc:
        raise CsvFormatError('Expected UTF-8 CSV') from exc

    return Summary({k: _decimal_amount(v) for k, v in totals.items()}, len(seen), issues)
