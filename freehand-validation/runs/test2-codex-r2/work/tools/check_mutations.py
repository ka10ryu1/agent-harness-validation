"""既知の実装変異を一時コピーに1件ずつ適用し、pytestで検知を確認する。"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
MUTATIONS = [
    ("overwrite_total", "totals[key] += first.amount", "totals[key] = first.amount"),
    ("merge_customers", "key = (first.customer_id,", 'key = ("all",'),
    ("drop_year", "isoformat()[:7]", "isoformat()[5:7]"),
    ("ignore_sign", "int(raw_amount)", "abs(int(raw_amount))"),
    ("round_via_float", "int(raw_amount)", "int(float(raw_amount))"),
    ("count_duplicates", "totals[key] += first.amount", "totals[key] += len(entries) * first.amount"),
    ("keep_conflicted_id", "any(invoice != first for _, invoice in entries)", "False"),
    ("ignore_date_conflict", "invoice != first",
     "(invoice.customer_id, invoice.amount) != (first.customer_id, first.amount)"),
    ("ignore_customer_conflict", "invoice != first",
     "(invoice.invoice_date, invoice.amount) != (first.invoice_date, first.amount)"),
    ("accept_compact_date", 'raw_date = fields["invoice_date"]',
     'raw_date = fields["invoice_date"]\n    if len(raw_date) == 8 and raw_date.isdigit():'
     '\n        raw_date = f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:]}"'),
    ("accept_invalid_day", "return RowIssue(line, \"invalid_date\", \"invoice_date\")\n\n    raw_amount",
     "invoice_date = date(2000, 1, 1)\n\n    raw_amount"),
    ("skip_missing_check", "if not fields[column]:", "if False:"),
    ("relax_amount_width", "{1,18}", "+"),
    ("shorten_amount_width", "{1,18}", "{1,17}"),
    ("shift_line", "line = reader.line_num + 1", "line = reader.line_num"),
    ("unsorted_issues", "sorted(issues, key=lambda issue: issue.line)", "issues"),
]


def run_tests(directory):
    report = directory / "report.xml"
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--junitxml", str(report)],
        cwd=directory, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    if result.returncode == 0:
        return True
    if result.returncode == 1 and report.exists():
        tree = ElementTree.parse(report)
        if tree.find(".//error") is None and tree.find(".//testcase/failure") is not None:
            return False
    raise RuntimeError(result.stdout)


def main():
    source = (ROOT / "invoice_summary.py").read_text(encoding="utf-8")
    killed = 0
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        module = directory / "invoice_summary.py"
        shutil.copytree(ROOT / "tests", directory / "tests", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(ROOT / "pyproject.toml", directory)
        module.write_text(source, encoding="utf-8")
        if not run_tests(directory):
            raise RuntimeError("Baseline tests failed")
        for name, original, changed in MUTATIONS:
            if source.count(original) != 1:
                raise ValueError(f"{name}: expected one source match")
            module.write_text(source.replace(original, changed), encoding="utf-8")
            passed = run_tests(directory)
            if not passed:
                killed += 1
            print(f"{name}: {'SURVIVED' if passed else 'detected'}", flush=True)
    print(f"Detected {killed}/{len(MUTATIONS)}")
    return int(killed != len(MUTATIONS))


if __name__ == "__main__":
    raise SystemExit(main())
