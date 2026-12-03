from decimal import Decimal

import pytest

from invoice_summary import CsvFormatError, aggregate_csv


def test_customer_month_and_sum(csv_file):
    result = aggregate_csv(csv_file(
        'A,C1,2024-01-01,0.10\n'
        'B,C1,2024-01-31,0.20\n'
        'C,C2,2024-01-31,30\n'
        'D,C1,2024-02-01,5.1\n'
    ))
    assert result.totals == {('C1', '2024-01'): Decimal('0.30'),
                             ('C2', '2024-01'): Decimal('30.00'),
                             ('C1', '2024-02'): Decimal('5.10')}
    assert result.accepted == 4
    assert result.issues == []


def test_duplicate_and_invalid_rows(csv_file):
    result = aggregate_csv(csv_file(
        'A,C,2024-01-02,8\n'
        'A,C,2024-01-02,8\n'
        'B,   ,2024-01-02,9\n'
        'C,C,2024-02-30,7\n'
        'D,C,2024-01-02,NaN\n'
    ))
    assert result.totals == {('C', '2024-01'): Decimal('8')}
    assert result.accepted == 1
    assert [(i.line, i.code) for i in result.issues] == [
        (3, 'duplicate'), (4, 'missing_value'), (5, 'invalid_date'), (6, 'invalid_amount')]


def test_missing_header(csv_file):
    with pytest.raises(CsvFormatError):
        aggregate_csv(csv_file('', header='invoice_id,amount\n'))
