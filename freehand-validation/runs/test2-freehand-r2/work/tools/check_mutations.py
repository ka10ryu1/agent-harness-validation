"""Run each single-line fault on a disposable copy, never on the working tree."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
# (name, original snippet, replacement)
MUTANTS = [
    ('overwrite subtotal', '+= amount', '= amount'),
    ('group by day', 'day.isoformat()[:7]', 'day.isoformat()'),
    ('count duplicate', 'if invoice_id in seen:', 'if False:'),
    ('ignore conflicting customer', 'seen[invoice_id] == record', 'seen[invoice_id][1:] == record[1:]'),
    ('allow compact ISO date', 'if not _DATE.fullmatch(raw_date):', 'if False:'),
    ('drop credit sign', 'return -value if sign else value', 'return value'),
    ('lose precision via float', 'int(whole) * 100', 'int(float(whole)) * 100'),
    ('ignore duplicate header', 'sorted(header) != sorted(_FIELDS)', 'set(header) != set(_FIELDS)'),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--suite', choices=['core', 'all'], default='all')
    args = parser.parse_args()
    killed = 0
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        for folder in ['invoice_summary', 'tests']:
            shutil.copytree(ROOT / folder, root / folder, ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copy(ROOT / 'pyproject.toml', root)
        module = root / 'invoice_summary' / '__init__.py'
        original = module.read_text(encoding='utf-8')
        cmd = [sys.executable, '-B', '-m', 'pytest', '-q',
               'tests/test_core.py' if args.suite == 'core' else 'tests']
        subprocess.run(cmd, cwd=root, check=True)
        for name, before, after in MUTANTS:
            if original.count(before) != 1:
                raise RuntimeError(f'stale mutation: {name}')
            module.write_text(original.replace(before, after), encoding='utf-8')
            proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
            if proc.returncode not in (0, 1):
                raise RuntimeError(proc.stdout + proc.stderr)
            killed += proc.returncode
            print(f'{"detected" if proc.returncode else "missed":8s} {name}')
    print(f'{killed}/{len(MUTANTS)} detected')
    return int(killed != len(MUTANTS))


if __name__ == '__main__':
    sys.exit(main())
