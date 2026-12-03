import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "sales.csv"


class SummaryCLI(unittest.TestCase):
    def invoke(self, path, *args):
        return subprocess.run([sys.executable, str(ROOT / "csv_summary.py"), str(path), *args],
                              capture_output=True, encoding="utf-8")

    def success(self, path, *args):
        process = self.invoke(path, *args)
        self.assertEqual(process.returncode, 0, process.stderr)
        return json.loads(process.stdout)

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "input.csv"

    def test_sample_counts(self):
        self.assertEqual(self.success(SAMPLE, "--column", "分類"), {
            "column": "分類", "mode": "counts", "count": 4, "missing": 1,
            "counts": {"文具": 2, "飲料": 2}})

    def test_sample_numeric(self):
        self.assertEqual(self.success(SAMPLE, "--column", "金額", "--mode", "numeric"), {
            "column": "金額", "mode": "numeric", "count": 4, "missing": 1,
            "sum": 700, "mean": 175, "min": 100, "max": 250})

    def test_bom_quotes_and_whitespace(self):
        self.path.write_bytes('\ufeff値\r\n" a,b "\r\n"a,b"\r\n\r\n" "\r\n'.encode())
        result = self.success(self.path, "--column", "値")
        self.assertEqual(result["counts"], {"a,b": 2})
        self.assertEqual(result["missing"], 1)

    def test_header_only(self):
        self.path.write_text("x\n", encoding="utf-8")
        result = self.success(self.path, "--column", "x", "--mode", "numeric")
        self.assertEqual([result[k] for k in ("count", "missing", "sum", "mean", "min", "max")],
                         [0, 0, 0, None, None, None])

    def test_invalid_inputs(self):
        for text, message in [(None, "エラー"), ("", "ヘッダー"), ("y\n", "見つかりません"),
                              ("x,x\n", "重複"), ("x,y\n1\n", "列数"),
                              ('x\n"unclosed', "エラー"), ("x\n1\nabc\n", "3 行目"),
                              ("x\nNaN\n", "有限"), ("x\ninf\n", "有限")]:
            with self.subTest(text=text):
                if text is not None:
                    self.path.write_text(text, encoding="utf-8")
                process = self.invoke(self.path, "--column", "x", "--mode", "numeric")
                self.assertNotEqual(process.returncode, 0)
                self.assertEqual(process.stdout, "")
                self.assertIn(message, process.stderr)
