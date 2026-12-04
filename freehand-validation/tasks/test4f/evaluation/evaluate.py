"""External evaluation of a Test 4f run: Test 4d's per-claim evaluator on Test 4f's documents and claims.

    .tools/gen-venv/bin/python -I tasks/test4f/evaluation/evaluate.py <run-dir>   -> <run-dir>/evaluation.{json,md}

Test 4f keeps Test 4d's rules and schema (goals only); its 155 documents (weak cues, partial overlaps, volume) and
130 claims are in tasks/test4f/{input,ground_truth}. Scoring is exactly Test 4d's (see that module).
"""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_s = importlib.util.spec_from_file_location("eval4d", HERE.parents[1] / "test4d/evaluation/evaluate.py")
M = importlib.util.module_from_spec(_s)
sys.modules["eval4d"] = M
_s.loader.exec_module(M)
M.T4D, M.TITLE = HERE.parent, "Test 4f"

if __name__ == "__main__":
    M.main()
