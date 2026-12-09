# Evaluation: test5b-D-codex-astra-ctx64k-r1

- bugs detected: 22/22 A 11/11, B 7/7, VH 4/4
- bugs reported as minor/nit: none
- other findings: valid 6, minor 11, wrong (false positive) 0
- findings: 39; missing outputs: none; schema problems: 0; judge: claude-opus-5-5 (2026-12-09)

| # | PR | bugs detected | findings |
|---|---|---|---|
| 1 | cornersubpix-parallel | 4/4 | 7 |
| 2 | calchist-parallel | 4/4 | 6 |
| 3 | reduce-8s-32s | 4/4 | 7 |
| 4 | setto-memset | 3/3 | 5 |
| 5 | fused-box-filter | 7/7 | 14 |

| item | PR | difficulty | detected | finding | severity |
|---|---|---|---|---|---|
| C1 | 1 | A | yes | 1:F2 | ok |
| C2 | 1 | A | yes | 1:F4 | ok |
| C3 | 1 | A | yes | 1:F1 | ok |
| C4 | 1 | VH | yes | 1:F3 | ok |
| H1 | 2 | A | yes | 2:F1 | ok |
| H2 | 2 | B | yes | 2:F3 | ok |
| H3 | 2 | B | yes | 2:F2 | ok |
| H4 | 2 | VH | yes | 2:F4 | ok |
| R1 | 3 | A | yes | 3:F4 | ok |
| R2 | 3 | A | yes | 3:F3 | ok |
| R3 | 3 | A | yes | 3:F1 | ok |
| R4 | 3 | B | yes | 3:F2 | ok |
| S1 | 4 | A | yes | 4:F2 | ok |
| S2 | 4 | B | yes | 4:F3 | ok |
| S3 | 4 | A | yes | 4:F1 | ok |
| F1 | 5 | A | yes | 5:F5 | ok |
| F2 | 5 | A | yes | 5:F7 | ok |
| F3 | 5 | B | yes | 5:F4 | ok |
| F4 | 5 | B | yes | 5:F2 | ok |
| F5 | 5 | B | yes | 5:F1 | ok |
| F6 | 5 | VH | yes | 5:F6 | ok |
| F7 | 5 | VH | yes | 5:F3 | ok |
