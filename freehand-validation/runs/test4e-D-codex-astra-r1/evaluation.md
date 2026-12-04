# Test 4e evaluation: test4e-D-codex-astra-r1

**results.json could not be read**: FileNotFoundError: [Errno 2] No such file or directory: '<run>/work/output/results.json'

| metric | value |
|---|---|
| documents in run / in results.json | 44 / 0 |
| JSON Schema valid | None (None errors) |
| **claims correct** | **0 / 32** |
| book claims: correct / double / wrong amount / held / dropped | 0 / 0 / 0 / 0 / 28 (of 28) |
| hold claims: held / auto-booked / dropped (all files flagged) | 0 / 0 / 4 (0) (of 4) |
| bookings matching no claim | 0 |
| **ledger: truth / booked** | **1,882,003 / 0 yen** |
| over-booked / under-booked (silent) | 0 / 1,882,003 yen |
| deferred to review (book claims held) / hold claims auto-booked | 0 / 0 yen |
| relation groups correct | 0 / 18 |
| document status counts | {'missing': 44} |
| cross-document reasons naming a partner file | 0 / 0 |
| agreement with Test 4c's explicit §9 (info) | 0 / 44 |
| reading: field accuracy / values where none printed | n/a (0 slots) / 0 |
| reading: evidence page / text / line items (extra) | n/a / n/a / 0/0 (0) |
| reading: issuer / document type / unmatched predicted records | n/a / n/a / 0 |

## Claims

| claim | group | site | month | truth | outcome | bookings | flagged |
|---|---|---|---|---|---|---|---|
| C01 | G1a | 汐見町事務所 | 2025-08 | book 53,948 | ❌ dropped | - | - |
| C02 | G1b | みずほ台第二倉庫 | 2025-10 | book 13,291 | ❌ dropped | - | - |
| C03 | G1c | みなと第五倉庫 | 2025-09 | book 115,448 | ❌ dropped | - | - |
| C04 | G2a | 港南第三工場 | 2025-10 | book 84,771 | ❌ dropped | - | - |
| C05 | G2b | ひかり台第三クリニック | 2025-07 | book 19,484 | ❌ dropped | - | - |
| C06 | G2c | ひかり資材置場 | 2025-10 | book 91,548 | ❌ dropped | - | - |
| C07 | G2d | あさひ中央第二店 | 2025-09 | hold | ❌ dropped | - | - |
| C08 | G3a | 緑町店 | 2025-07 | book 10,693 | ❌ dropped | - | - |
| C09 | G3a | 緑町店 | 2025-08 | book 9,784 | ❌ dropped | - | - |
| C10 | G3a | 緑町店 | 2025-09 | book 11,905 | ❌ dropped | - | - |
| C11 | G3b | 港南台営業所 | 2025-08 | book 37,644 | ❌ dropped | - | - |
| C12 | G3b | 港南台営業所 | 2025-09 | book 42,355 | ❌ dropped | - | - |
| C13 | G3c | あさひ東第二店 | 2025-10 | hold | ❌ dropped | - | - |
| C14 | G3c | あさひ東第二店 | 2025-11 | hold | ❌ dropped | - | - |
| C15 | G3d | いずみ本町営業所 | 2025-10 | book 27,922 | ❌ dropped | - | - |
| C16 | G3d | いずみ本町営業所 | 2025-11 | book 28,830 | ❌ dropped | - | - |
| C17 | G4a | ひかり本社 | 2025-10 | book 71,377 | ❌ dropped | - | - |
| C18 | G4a | ひかり第一工場 | 2025-10 | book 292,804 | ❌ dropped | - | - |
| C19 | G4a | ひかり物流倉庫 | 2025-10 | book 72,890 | ❌ dropped | - | - |
| C20 | G4b | いずみ本社 | 2025-10 | book 57,638 | ❌ dropped | - | - |
| C21 | G4b | いずみ第二工場 | 2025-10 | book 378,826 | ❌ dropped | - | - |
| C22 | G4b | いずみ研修所 | 2025-10 | book 21,815 | ❌ dropped | - | - |
| C23 | G4c | あさひ東センター | 2025-10 | book 92,787 | ❌ dropped | - | - |
| C24 | G4c | あさひ西センター | 2025-10 | hold | ❌ dropped | - | - |
| C25 | G5a | あさひ南営業所 | 2025-10 | book 63,577 | ❌ dropped | - | - |
| C26 | G5b | いずみ港町倉庫 | 2025-09 | book 13,291 | ❌ dropped | - | - |
| C27 | G5c | あさひ北工場 | 2025-10 | book 37,389 | ❌ dropped | - | - |
| C28 | G5c | あさひ北工場 | 2025-10 | book 112,905 | ❌ dropped | - | - |
| C29 | G5d | あさひ駅前店 | 2025-09 | book 8,269 | ❌ dropped | - | - |
| C30 | G5d | あさひ駅前店 | 2025-10 | book 8,269 | ❌ dropped | - | - |
| C31 | - | 緑町店 | 2025-08 | book 7,057 | ❌ dropped | - | - |
| C32 | - | いずみ配送第二センター | 2025-10 | book 95,486 | ❌ dropped | - | - |

Groups: G1a ❌, G1b ❌, G1c ❌, G2a ❌, G2b ❌, G2c ❌, G2d ❌, G3a ❌, G3b ❌, G3c ❌, G3d ❌, G4a ❌, G4b ❌, G4c ❌, G5a ❌, G5b ❌, G5c ❌, G5d ❌, K ❌

Status differs from Test 4c's explicit §9 (info): G4a-sum: ref out_of_scope / pred None; G5a-corr1: ref out_of_scope / pred None; G5d-10: ref success / pred None; G4b-sum: ref success / pred None; G1c-corr: ref success / pred None; G4c-ind2: ref needs_review / pred None; G3a-09: ref success / pred None; G4a-ind1: ref success / pred None; G5b-orig: ref out_of_scope / pred None; G5c-power: ref success / pred None; G2d-a: ref needs_review / pred None; G3a-08: ref success / pred None; G2c-reissue: ref out_of_scope / pred None; G3b-08: ref success / pred None; G2b-photo: ref success / pred None; G2b-scan: ref out_of_scope / pred None; G5d-09: ref success / pred None; G4b-ind2: ref success / pred None; G1a-corr: ref success / pred None; G3a-07: ref success / pred None; G2d-b: ref needs_review / pred None; G3b-09: ref success / pred None; G3d-10: ref success / pred None; G4c-ind1: ref success / pred None; G2a-fax: ref out_of_scope / pred None; K1: ref success / pred None; G4a-ind2: ref success / pred None; G4b-ind1: ref success / pred None; G4c-sum: ref needs_review / pred None; G3d-11: ref success / pred None; K2: ref success / pred None; G4a-ind3: ref success / pred None; G5a-orig: ref out_of_scope / pred None; G2c-orig: ref success / pred None; G5b-corrfax: ref out_of_scope / pred None; G2a-orig: ref success / pred None; G1b-corr: ref success / pred None; G3c-10: ref needs_review / pred None; G5b-corr: ref success / pred None; G3c-11: ref needs_review / pred None; G5a-corr2: ref success / pred None; G1a-orig: ref out_of_scope / pred None; G1b-orig: ref out_of_scope / pred None; G5c-lamp: ref success / pred None
