from decimal import Decimal, localcontext

import pytest

from invoice_summary import CsvFormatError, Issue, aggregate_csv


def test_exact_amounts_even_with_low_decimal_precision(csv_file):
    path = csv_file('A,X,2024-12-30,999999999999999999.99\n'
                    'B,X,2024-12-31,+0.01\n'
                    'C,X,2025-12-31,-12.3\n')
    with localcontext() as ctx:
        ctx.prec = 4
        result = aggregate_csv(path)
    assert result.totals == {('X', '2024-12'): Decimal('1000000000000000000.00'),
                             ('X', '2025-12'): Decimal('-12.30')}
    assert all(isinstance(v, Decimal) and v.as_tuple().exponent == -2
               for v in result.totals.values())
    assert not result.issues


def test_first_valid_invoice_wins_even_across_customers(csv_file):
    result = aggregate_csv(csv_file('A,X,2023-02-29,100\n'
                                    ' A , X ,2024-02-29,001.5\n'
                                    'A,Y,2024-02-29,1.50\n'
                                    'A,X,2024-02-28,1.50\n'
                                    'A,X,2024-02-29,2.50\n'
                                    'A,X,2024-02-29,+1.50\n'))
    assert result.accepted == 1
    assert result.totals == {('X', '2024-02'): Decimal('1.50')}
    assert result.issues == [Issue(2, 'invalid_date', '2023-02-29'),
                             Issue(4, 'conflict', 'A'), Issue(5, 'conflict', 'A'),
                             Issue(6, 'conflict', 'A'), Issue(7, 'duplicate', 'A')]


def test_csv_quoting_column_order_and_physical_lines(csv_file):
    result = aggregate_csv(csv_file('0,"顧客,\nA",2024-01-01,001\r\n'
                                    '\r\n'
                                    '1,short\r\n'
                                    '1,C,2024-01-01,002,extra\r\n'
                                    '0,"顧客,\nA",2024-01-01,001\r\n',
                                    header='\ufeffamount, customer_id,invoice_date,invoice_id\r\n'))
    assert result.totals == {('顧客,\nA', '2024-01'): Decimal('0.00')}
    assert result.accepted == 1
    assert result.issues == [Issue(5, 'column_count', '2 columns'),
                             Issue(6, 'column_count', '5 columns'), Issue(7, 'duplicate', '001')]


@pytest.mark.parametrize('amount', ['1.234', '1e3', '1_000', 'Infinity', '1234567890123456789'])
def test_skip_invalid_amount_without_rounding(csv_file, amount):
    result = aggregate_csv(csv_file(f'A,C,2024-01-01,{amount}\n'))
    assert result.accepted == 0 and result.totals == {}
    assert result.issues == [Issue(2, 'invalid_amount', amount)]


@pytest.mark.parametrize('day', ['20240101', '2024-W01-1', '2024-2-01', '0000-01-01'])
def test_require_iso_calendar_date(csv_file, day):
    result = aggregate_csv(csv_file(f'A,C,{day},0\n'))
    assert result.issues == [Issue(2, 'invalid_date', day)]


@pytest.mark.parametrize('idx,name', list(enumerate(('invoice_id', 'customer_id', 'invoice_date', 'amount'))))
def test_require_each_field(csv_file, idx, name):
    row = ['001', 'C', '2025-01-01', '0']
    row[idx] = ' '
    result = aggregate_csv(csv_file(','.join(row)))
    assert result.totals == {} and result.accepted == 0
    assert result.issues == [Issue(2, 'missing_value', name)]


@pytest.mark.parametrize('header', ['', 'invoice_id,customer_id,invoice_date,amount,amount\n',
                                    'invoice_id,customer_id,invoice_date,amount,currency\n'])
def test_reject_invalid_schema(csv_file, header):
    with pytest.raises(CsvFormatError):
        aggregate_csv(csv_file('', header=header))


def test_header_only(csv_file):
    result = aggregate_csv(csv_file(''))
    assert result.accepted == 0 and result.issues == [] and result.totals == {}


def test_broken_quoting_aborts_file(csv_file):
    path = csv_file('A,C,2024-01-11,42\n"dangling,quote\n')
    with pytest.raises(CsvFormatError, match='line 3'):
        aggregate_csv(path)


def test_bad_encoding_aborts_file(csv_file):
    path = csv_file('')
    with path.open('ab') as stream:
        stream.write(b'B,\xff,2024-01-01,42\n')
    with pytest.raises(CsvFormatError):
        aggregate_csv(path)
