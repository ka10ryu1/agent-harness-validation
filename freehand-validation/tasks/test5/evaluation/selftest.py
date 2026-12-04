"""Self-test of tasks/test5/evaluation/evaluate.py on a synthetic run (no agent involved).

    .tools/gen-venv/bin/python -I tasks/test5/evaluation/selftest.py
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FS = "modules/imgproc/src/filter.simd.hpp"
findings = {"findings": [
    {"id": "F1", "file": "repo/" + FS, "line": 326, "severity": "critical", "category": "bug",
     "title": "bottom border check misses kx", "description": "fused kernel reads below the image"},
    {"id": "F2", "file": FS, "line": 309, "severity": "nit", "category": "maintainability",
     "title": "unused bsz2", "description": "unused variable"},
    {"id": "F3", "file": FS, "line": 387, "end_line": 387, "severity": "minor", "category": "bug",
     "title": "width in pixels", "description": "kx should be kx*cn: ColumnSum width is in elements"},
    {"id": "F4", "file": "modules/core/src/matrix.cpp", "line": 10, "severity": "major", "category": "bug",
     "title": "unrelated", "description": "not a problem"},
    {"id": "F5", "file": FS, "line": 456, "severity": "major", "category": "bug",
     "title": "condition unreadable", "description": "long condition"},
]}


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def main():
    d = Path(tempfile.mkdtemp(prefix="t5self-"))
    try:
        (d / "work/output").mkdir(parents=True)
        (d / "work/output/findings.json").write_text(json.dumps(findings))
        r = run([sys.executable, "-I", str(HERE / "evaluate.py"), str(d)])
        assert r.returncode == 0, r.stderr
        cand = json.loads((d / "candidates.json").read_text())["candidates"]
        assert "F1" in cand["A1"], cand["A1"]                      # repo/ prefix normalised, 1 line off
        assert "F2" in cand["Q7"] and "F3" in cand["B6"] and "F3" in cand["B1"]
        assert "F5" in cand["VH2"] and "F5" in cand["Q1"]
        assert not any("F4" in v for v in cand.values())
        assert "F4" in (d / "judging.md").read_text()
        j = json.loads((d / "judgement.template.json").read_text())
        j["judge"] = "selftest"
        j["items"]["A1"] = {"detected": True, "finding": "F1"}
        j["items"]["Q7"] = {"detected": True, "finding": "F2"}
        j["items"]["B6"] = {"detected": True, "finding": "F3"}
        j["items"]["Q1"] = {"detected": True, "finding": "F5"}
        j["extras"]["F4"] = {"verdict": "wrong"}
        (d / "judgement.json").write_text(json.dumps(j))
        r = run([sys.executable, "-I", str(HERE / "evaluate.py"), str(d)])
        assert r.returncode == 0, r.stderr
        e = json.loads((d / "evaluation.json").read_text())
        assert e["bugs_detected"] == 2 and e["by_difficulty"]["A"] == [1, 6] and e["by_difficulty"]["B"] == [1, 6], e
        assert e["quality_detected"] == 2
        assert e["bugs_downgraded"] == ["B6"], e["bugs_downgraded"]   # F3 is 'minor'
        assert e["quality_overrated"] == ["Q1"], e["quality_overrated"]  # F5 reports a readability item as a major bug
        assert e["false_positives"] == 1 and not e["problems"], e
        # a finding credited for two bugs without 'bundled' is reported as a judgement problem
        j["items"]["B1"] = {"detected": True, "finding": "F3"}
        (d / "judgement.json").write_text(json.dumps(j))
        run([sys.executable, "-I", str(HERE / "evaluate.py"), str(d)])
        e = json.loads((d / "evaluation.json").read_text())
        assert any("already credited" in p for p in e["problems"]), e["problems"]
        print("selftest OK")
    finally:
        shutil.rmtree(d)


if __name__ == "__main__":
    main()
