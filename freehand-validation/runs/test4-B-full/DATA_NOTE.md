# Data version note

This run used data v1, generated before the fix of 2026-12-04. In v1, S3 (`4f14ea5e68.pdf`) and M3 (`cc38a8d12e.pdf`) printed fractional kg
weights rounded to integers ("2,532"), while the ground truth kept 2531.5. In M3 the printed row quantities were
rounded too, so rows did not sum to the printed site totals.

The agent extracted the printed values and flagged the M3 inconsistency (`inconsistent_values`). Both
"errors" in `evaluation.md` are therefore ground-truth defects, not agent errors. The generator was fixed: fractional
values are printed with their decimal, and the verifier now checks that each printed number equals its truth value.
Phase B was re-run on the corrected data as `test4-B-full-r2`. The other 28 PDFs are byte-identical between v1 and v2.
