"""Run a targeted mutation check against isolated copies of the package."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
# Each entry changes one observable behavior of summarize_csv.
MUTATIONS = [
    ("reset running sum", "sums.get(key, 0) + invoice.cents", "invoice.cents"),
    ("ignore customer", "invoice.customer, invoice.issued", "'A', invoice.issued"),
    ("ignore year", "isoformat()[:7]", "isoformat()[5:7]"),
    ("accept compact dates", "if not _DATE.fullmatch(raw_date):", "if False:"),
    ("accept impossible dates", 'except ValueError:\n        return RowIssue(line, "invalid_date", "invoice_date")',
     "except ValueError:\n        issued = date(2024, 1, 1)"),
    ("ignore missing customer", "if not row[field]:", "if not row[field] and field != 'customer_id':"),
    ("accept extra decimals", "{1,2})?", "{1,3})?"),
    ("drop subunit credit sign", 'int(whole + fraction.ljust(2, "0"))',
     'int(whole + fraction.ljust(2, "0")) * (-1 if whole == "-0" else 1)'),
    ("round with ambient precision", "return Decimal(f", "return +Decimal(f"),
    ("sum conflicting invoice", "if group.conflict:", "if False:"),
    ("ignore conflicting customer", "if invoice != group.first:",
     "if (invoice.issued, invoice.cents) != (group.first.issued, group.first.cents):"),
    ("ignore conflicting day", "if invoice != group.first:",
     "if (invoice.customer, invoice.cents) != (group.first.customer, group.first.cents):"),
    ("clear earlier conflict", "if invoice != group.first:\n                        group.conflict = True",
     "group.conflict = invoice != group.first"),
    ("mark original as duplicate", "in group.lines[1:]", "in group.lines"),
    ("return unsorted issues", "sorted(issues, key=lambda issue: issue.line)", "issues"),
    ("accept extra columns", "len(values) != len(header)", "len(values) < len(header)"),
    ("report ending line", 'RowIssue(line, "column_count")', 'RowIssue(reader.line_num, "column_count")'),
    ("disable strict CSV parser", "strict=True", "strict=False"),
]


def run_tests(directory):
    env = {**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--tb=line", "-x"], cwd=directory,
        env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )


def main():
    with TemporaryDirectory() as temp:
        work = Path(temp)
        shutil.copytree(ROOT / "tests", work / "tests", ignore=shutil.ignore_patterns("__pycache__"))
        package = work / "invoice_summary"
        package.mkdir()
        target = package / "__init__.py"
        source = (ROOT / "invoice_summary" / "__init__.py").read_text(encoding="utf-8")
        target.write_text(source, encoding="utf-8")
        baseline = run_tests(work)
        if baseline.returncode:
            raise RuntimeError(baseline.stdout)
        killed = 0
        for name, original, replacement in MUTATIONS:
            if source.count(original) != 1:
                raise ValueError(f"Mutation anchor must match exactly once: {name}")
            target.write_text(source.replace(original, replacement), encoding="utf-8")
            result = run_tests(work)
            if result.returncode == 1 and "FAILED tests/" in result.stdout:
                killed += 1
                print(f"detected  {name}")
            elif result.returncode == 0:
                print(f"survived  {name}")
            else:
                raise RuntimeError(result.stdout)
        print(f"{killed}/{len(MUTATIONS)} detected")
        return int(killed != len(MUTATIONS))


if __name__ == "__main__":
    sys.exit(main())
