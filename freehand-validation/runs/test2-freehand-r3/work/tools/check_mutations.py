"""Run selected single-fault regressions on temporary copies, never the working tree."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
# Each change must apply to exactly one expression in the reference implementation.
MUTATIONS = {
    "overwrite_subtotal": ("totals.get(group, 0) + invoice.cents", "invoice.cents"),
    "omit_customer": ("(invoice.customer, invoice.day", "('', invoice.day"),
    "drop_month": ("isoformat()[:7]", "isoformat()[:4]"),
    "count_duplicates": ('key = fields["invoice_id"]', 'key = fields["invoice_id"] + str(line)'),
    "keep_conflicting_id": ("if key in conflicts:", "if False:"),
    "ignore_day_in_duplicate": ("invoice == original", "(invoice.customer, invoice.day.month, invoice.cents) == (original.customer, original.day.month, original.cents)"),
    "lose_negative_sign": ("-cents if sign else cents", "cents"),
    "misread_tenths": ('ljust(2, "0")', 'rjust(2, "0")'),
    "accept_compact_date": ('raw_date = fields["invoice_date"]',
                            'raw_date = re.sub(r"^(\\d{4})(\\d{2})(\\d{2})$", r"\\1-\\2-\\3", fields["invoice_date"])'),
    "keep_whitespace": ("s.strip() for s in row", "s for s in row"),
    "allow_duplicate_header": ("len(header) != len(_FIELDS) or ", ""),
    "round_large_amount": ("_money(value) for group", "_money(int(float(value))) for group"),
}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline", action="store_true", help="use only the initial test")
    baseline = p.parse_args().baseline
    target = "tests/test_basic.py" if baseline else "tests"
    detected = 0
    with TemporaryDirectory() as temp:
        work = Path(temp)
        shutil.copytree(ROOT / "tests", work / "tests", ignore=shutil.ignore_patterns("__pycache__"))
        (work / "invoice_summary").mkdir()
        module = work / "invoice_summary/__init__.py"
        source = (ROOT / "invoice_summary/__init__.py").read_text(encoding="utf-8")

        def run(text):
            module.write_text(text, encoding="utf-8")
            return subprocess.run([sys.executable, "-B", "-m", "pytest", "-qx", target],
                                  cwd=work, env={**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
                                  capture_output=True, text=True, timeout=30)

        control = run(source)
        if control.returncode != 0:
            sys.exit(control.stdout + control.stderr)
        for name, (before, after) in MUTATIONS.items():
            if source.count(before) != 1:
                sys.exit(f"Mutation anchor changed: {name}")
            result = run(source.replace(before, after))
            if result.returncode not in (0, 1):
                sys.exit(result.stdout + result.stderr)
            killed = result.returncode == 1
            detected += killed
            print(f"{name}: {'detected' if killed else 'survived'}")
    print(f"Detected {detected}/{len(MUTATIONS)}")
    return 0 if baseline or detected == len(MUTATIONS) else 1


if __name__ == "__main__":
    sys.exit(main())
