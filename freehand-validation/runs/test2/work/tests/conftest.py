import pytest

HEADER = 'invoice_id,customer_id,invoice_date,amount\n'


@pytest.fixture
def csv_file(tmp_path):
    def write(body, *, header=HEADER):
        path = tmp_path / 'invoices.csv'
        path.write_bytes((header + body).encode('utf-8'))
        return path
    return write
