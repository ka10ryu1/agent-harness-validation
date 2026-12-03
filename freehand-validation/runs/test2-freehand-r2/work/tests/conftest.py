import pytest

HEADER = 'invoice_id,customer_id,invoice_date,amount\n'


@pytest.fixture
def write_csv(tmp_path):
    def write(text, *, with_header=True):
        path = tmp_path / 'invoices.csv'
        path.write_bytes(((HEADER if with_header else '') + text).encode('utf-8'))
        return path

    return write
