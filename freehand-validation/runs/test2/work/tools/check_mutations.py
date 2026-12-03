"""Run curated single-fault mutations in disposable project copies."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MUTATIONS = {
    'overwrite_total': ('totals.get(key, 0) + cents', 'cents'),
    'merge_customers': ('key = (customer,', "key = ('all',"),
    'group_by_day': ('day.isoformat()[:7]', 'day.isoformat()'),
    'count_duplicates': ('if invoice_id in seen:', 'if False:'),
    'drop_whitespace_trim': ('v.strip() for v in row', 'v for v in row'),
    'ignore_credit_sign': ("-cents if sign == '-' else cents", 'cents'),
    'round_via_float': ('100 * int(whole)', '100 * int(float(whole))'),
    'hide_id_conflict': ("else 'conflict'", "else 'duplicate'"),
    'logical_line_numbers': ('line = reader.line_num + 1', 'line = len(seen) + len(issues) + 2'),
    'allow_extra_precision': ('[0-9]{1,2}', '[0-9]{1,3}'),
    'accept_duplicate_header': ('sorted(header) != sorted(_FIELDS)', 'set(header) != set(_FIELDS)'),
    'allow_unclosed_quote': ('strict=True', 'strict=False'),
}


def run_tests(folder, target):
    env = {**os.environ, 'PYTHONPATH': '', 'PYTHONDONTWRITEBYTECODE': '1',
           'PYTEST_DISABLE_PLUGIN_AUTOLOAD': '1', 'PYTEST_ADDOPTS': ''}
    return subprocess.run([sys.executable, '-m', 'pytest', '-q', target], cwd=folder,
                          env=env, capture_output=True, text=True, timeout=60)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', action='store_true', help='use only the initial tests')
    args = parser.parse_args()
    target = 'tests/test_summary.py' if args.baseline else 'tests'
    killed = 0
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        for name in ('invoice_summary', 'tests'):
            shutil.copytree(ROOT / name, folder / name, ignore=shutil.ignore_patterns('__pycache__'))
        original = run_tests(folder, target)
        if original.returncode != 0:
            sys.exit(original.stdout + original.stderr)
        print(original.stdout.strip().splitlines()[-1], '(unmodified)')
        core = folder / 'invoice_summary/core.py'
        source = core.read_text(encoding='utf-8')
        for name, (old, new) in MUTATIONS.items():
            if source.count(old) != 1:
                sys.exit(f'Stale mutation: {name}')
            core.write_text(source.replace(old, new), encoding='utf-8')
            result = run_tests(folder, target)
            if result.returncode not in (0, 1):
                sys.exit(result.stdout + result.stderr)
            print(name, 'detected' if result.returncode else 'survived')
            killed += result.returncode
    print(f'{killed}/{len(MUTATIONS)} detected')
    return 0 if args.baseline or killed == len(MUTATIONS) else 1


if __name__ == '__main__':
    sys.exit(main())
