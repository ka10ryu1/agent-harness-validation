from decimal import Decimal

from invoice_summary import Issue, aggregate_csv


def test_rollup(write_csv):
    result = aggregate_csv(write_csv(
        'a,青葉,2024-01-01,1.25\n'
        'b,青葉,2024-01-31,2.10\n'
        'c,北,2024-01-31,90\n'
        'd,青葉,2025-01-01,4.5\n'
        'e,青葉,2024-02-01,0\n'
    ))
    assert result.totals == {
        ('青葉', '2024-01'): Decimal('3.35'), ('北', '2024-01'): Decimal('90'),
        ('青葉', '2025-01'): Decimal('4.50'), ('青葉', '2024-02'): Decimal('0'),
    }
    assert result.accepted_rows == 5
    assert result.issues == []


def test_rejected_rows(write_csv):
    result = aggregate_csv(write_csv(
        'a,A,2023-02-28,3\n'
        'a,A,2023-02-28,3.00\n'
        'b,,2023-02-28,4\n'
        'c,A,2023-02-29,2\n'
        'a,B,2023-02-28,3\n'
        'd,A,2023-02-28,NaN\n'
    ))
    assert result.totals == {('A', '2023-02'): Decimal('3.00')}
    assert result.accepted_rows == 1
    assert result.issues == [
        Issue(3, 'duplicate', 'invoice_id'), Issue(4, 'missing', 'customer_id'),
        Issue(5, 'invalid_date', 'invoice_date'), Issue(6, 'conflict', 'invoice_id'),
        Issue(7, 'invalid_amount', 'amount'),
    ]
