from decimal import Decimal, localcontext

import pytest

from invoice_summary import CsvFormatError, Issue, Summary, aggregate_csv


@pytest.mark.parametrize('value', ['20240229', '2024-W09-4', '2024-2-29', '0000-01-01', '2024-04-31'])
def test_only_extended_calendar_dates(write_csv, value):
    result = aggregate_csv(write_csv(f'a,A,{value},1\na,A,2024-02-29,2\n'))
    # An invalid occurrence must not claim the ID of the later valid invoice.
    assert result == Summary({('A', '2024-02'): Decimal('2.00')}, 1,
                             [Issue(2, 'invalid_date', 'invoice_date')])


def test_exact_large_amount_and_credit(write_csv):
    with localcontext() as context:
        context.prec = 6
        result = aggregate_csv(write_csv(
            'a,A,2024-01-01,999999999999999999.99\n'
            'b,A,2024-01-02,0.02\n'
            'c,B,2024-01-02,-0.1\n'
            'd,B,2024-01-03,0.01\n'
        ))
    assert result == Summary({('A', '2024-01'): Decimal('1000000000000000000.01'),
                              ('B', '2024-01'): Decimal('-0.09')}, 4, [])


@pytest.mark.parametrize('header', [
    '', 'invoice_id,customer_id,amount', 'invoice_id,customer_id,invoice_date,amount,other',
    'invoice_id,customer_id,invoice_date,amount,amount',
])
def test_invalid_schema_is_fatal(write_csv, header):
    with pytest.raises(CsvFormatError):
        aggregate_csv(write_csv(header, with_header=False))


def test_no_records(write_csv):
    assert aggregate_csv(write_csv('\n')) == Summary({}, 0, [])


def test_unclosed_quoted_field_is_fatal(write_csv):
    with pytest.raises(CsvFormatError):
        aggregate_csv(write_csv('a,A,2024-02-01,1\nb,"open,2024-02-01,2\n'))


def test_csv_layout_and_physical_line_numbers(write_csv):
    result = aggregate_csv(write_csv(
        '\ufeffamount,customer_id,invoice_id,invoice_date\r\n'
        ' 1.0 ," 青,\n葉 ", a ,2024-02-29\r\n'
        '\r\n'
        '1,"青,\n葉",a,2024-02-29\r\n'
        '1,A,b\r\n'
        '1,A,b,2024-02-29,extra\r\n', with_header=False))
    assert result == Summary({('青,\n葉', '2024-02'): Decimal('1.00')}, 1, [
        Issue(5, 'duplicate', 'invoice_id'), Issue(7, 'column_count'), Issue(8, 'column_count'),
    ])


@pytest.mark.parametrize('idx,field', list(enumerate(['invoice_id', 'customer_id', 'invoice_date', 'amount'])))
def test_missing_required_value(write_csv, idx, field):
    cells = ['a', 'A', '2024-01-01', '12']
    cells[idx] = '  '
    assert aggregate_csv(write_csv(','.join(cells))) == Summary({}, 0, [Issue(2, 'missing', field)])


@pytest.mark.parametrize('amount', ['1.001', '1e2', '+4', 'Infinity', '1234567890123456789', '1,000'])
def test_invalid_amount(write_csv, amount):
    assert aggregate_csv(write_csv(f'a,A,2024-01-01,"{amount}"')) == Summary(
        {}, 0, [Issue(2, 'invalid_amount', 'amount')])


def test_conflicting_rows_do_not_replace_first(write_csv):
    result = aggregate_csv(write_csv(
        'x,A,2024-01-01,10\nx,A,2024-01-01,11\n'
        'x,A,2024-01-02,10\nx,A,2024-01-01,10.0\n'
    ))
    assert result == Summary({('A', '2024-01'): Decimal('10.00')}, 1, [
        Issue(3, 'conflict', 'invoice_id'), Issue(4, 'conflict', 'invoice_id'),
        Issue(5, 'duplicate', 'invoice_id'),
    ])
