"""Self-test of the Test 4e evaluation: Test 4d's self-test (oracle, other valid handlings, injected errors) with Test 4e's
spec. Test 4e's schema has no cross-document codes or related_files: cross-document reasons are written as "other".

    .tools/gen-venv/bin/python -I tasks/test4e/evaluation/selftest.py
"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_s = importlib.util.spec_from_file_location("selftest4d", HERE.parents[1] / "test4d/evaluation/selftest.py")
S = importlib.util.module_from_spec(_s)
_s.loader.exec_module(S)
S.T4D, S.EVAL = HERE.parent, HERE / "evaluate.py"
S.CODES, S.WITH_RELATED = {"not_booked": "other", "conflict": "other"}, False

if __name__ == "__main__":
    S.main()
