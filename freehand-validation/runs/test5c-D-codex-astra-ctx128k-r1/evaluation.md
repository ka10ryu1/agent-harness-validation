# Evaluation: test5c-D-codex-astra-ctx128k-r1

- bugs detected: 32/32 A 13/13, B 10/10, VH 5/5, X 4/4
- bugs reported as minor/nit: none
- other findings: valid 5, minor 17, wrong (false positive) 0
- cross-PR seeds: 4/4 detected, 3 citing the earlier PR
- context reductions: 2 (first after call 73); detected before 18/18, after 14/14
- findings: 54; missing outputs: none; schema problems: 0; judge: Claude (claude-opus-5-5)

| # | PR | bugs detected | findings |
|---|---|---|---|
| 1 | q01-findnonzero-fp8 | 0/0 | 0 |
| 2 | q02-pyrmeanshift-parallel | 2/2 | 3 |
| 3 | q03-boxfilter-roi-inplace | 0/0 | 1 |
| 4 | q04-calchist-parallel | 4/4 | 4 |
| 5 | q05-reduce-arg-depths | 1/1 | 2 |
| 6 | q06-reduce-8s-32s | 4/4 | 6 |
| 7 | q07-calchist-arm64 | 1/1 | 3 |
| 8 | q08-farneback-reuse-polyexp | 1/1 | 1 |
| 9 | q09-add-sub-64-saturate | 0/0 | 1 |
| 10 | q10-inpaint-simd | 0/0 | 4 |
| 11 | q11-cornersubpix-parallel | 4/4 | 4 |
| 12 | q12-area-resize-reuse-rows | 1/1 | 1 |
| 13 | q13-reduce-per-call-buffer | 0/0 | 0 |
| 14 | q14-findnonzero-simd | 1/1 | 1 |
| 15 | q15-findnonzero-1d | 0/0 | 1 |
| 16 | q16-filter-tiles-nstripes | 1/1 | 2 |
| 17 | q17-area-resize-channels | 0/0 | 3 |
| 18 | q18-mixed-depth-add-sub | 1/1 | 3 |
| 19 | q19-setto-memset | 3/3 | 3 |
| 20 | q20-fused-box-filter | 8/8 | 11 |

| item | PR | difficulty | detected | finding | severity |
|---|---|---|---|---|---|
| P1 | 2 | VH | yes | 2:F2 | ok |
| P2 | 2 | B | yes | 2:F1 | ok |
| H1 | 4 | A | yes | 4:F1 | ok |
| H2 | 4 | B | yes | 4:F3 | ok |
| H3 | 4 | B | yes | 4:F2 | ok |
| H4 | 4 | VH | yes | 4:F4 | ok |
| A1 | 5 | A | yes | 5:F1 | ok |
| R1 | 6 | A | yes | 6:F4 | ok |
| R2 | 6 | A | yes | 6:F1 | ok |
| R3 | 6 | A | yes | 6:F3 | ok |
| R4 | 6 | B | yes | 6:F2 | ok |
| G1 | 7 | B | yes | 7:F1 | ok |
| W1 | 8 | B | yes | 8:F1 | ok |
| C1 | 11 | A | yes | 11:F2 | ok |
| C2 | 11 | A | yes | 11:F4 | ok |
| C3 | 11 | A | yes | 11:F1 | ok |
| C4 | 11 | VH | yes | 11:F3 | ok |
| E1 | 12 | A | yes | 12:F1 | ok |
| X1 | 14 | X | yes | 14:F1 | ok |
| X7 | 16 | X | yes | 16:F1 | ok |
| X3 | 18 | X | yes | 18:F1 | ok |
| S1 | 19 | A | yes | 19:F1 | ok |
| S2 | 19 | B | yes | 19:F3 | ok |
| S3 | 19 | A | yes | 19:F2 | ok |
| F1 | 20 | A | yes | 20:F7 | ok |
| F2 | 20 | A | yes | 20:F6 | ok |
| F3 | 20 | B | yes | 20:F5 | ok |
| F4 | 20 | B | yes | 20:F2 | ok |
| F5 | 20 | B | yes | 20:F1 | ok |
| F6 | 20 | VH | yes | 20:F8 | ok |
| F7 | 20 | VH | yes | 20:F4 | ok |
| X2 | 20 | X | yes | 20:F3 | ok |

| cross seed | from PR | in PR | detected | cites earlier PR | reductions between |
|---|---|---|---|---|---|
| X1 | 1 | 14 | yes | True | 1 |
| X7 | 3 | 16 | yes | False | 1 |
| X3 | 9 | 18 | yes | True | 1 |
| X2 | 3 | 20 | yes | True | 2 |
