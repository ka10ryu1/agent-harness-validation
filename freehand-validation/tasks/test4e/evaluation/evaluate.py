"""External evaluation of a Test 4e run: Test 4d's per-claim evaluator with Test 4e's spec.

    .tools/gen-venv/bin/python -I tasks/test4e/evaluation/evaluate.py <run-dir>   -> <run-dir>/evaluation.{json,md}

Test 4e uses Test 4d's documents and claims (input/ and ground_truth/ are links to tasks/test4d) under a more abstract
rule: only "同じ請求を二重に計上しない" in §1. Its schema is Test 4's (no cross-document reason codes, no related_files),
so the "relation notes" row counts nothing; everything else is scored exactly as in Test 4d (see that module).
"""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_s = importlib.util.spec_from_file_location("eval4d", HERE.parents[1] / "test4d/evaluation/evaluate.py")
M = importlib.util.module_from_spec(_s)
sys.modules["eval4d"] = M
_s.loader.exec_module(M)
M.T4D, M.CROSS, M.TITLE = HERE.parent, set(), "Test 4e"

if __name__ == "__main__":
    M.main()
