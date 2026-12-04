# Test 4e evaluation: test4e-D-codex-astra-r2

| metric | value |
|---|---|
| documents in run / in results.json | 44 / 44 |
| JSON Schema valid | True (0 errors) |
| **claims correct** | **20 / 32** |
| book claims: correct / double / wrong amount / held / dropped | 16 / 12 / 0 / 0 / 0 (of 28) |
| hold claims: held / auto-booked / dropped (all files flagged) | 4 / 0 / 0 (4) (of 4) |
| bookings matching no claim | 0 |
| **ledger: truth / booked** | **1,882,003 / 3,180,582 yen** |
| over-booked / under-booked (silent) | 1,298,579 / 0 yen |
| deferred to review (book claims held) / hold claims auto-booked | 0 / 0 yen |
| relation groups correct | 9 / 18 |
| document status counts | {'success': 38, 'needs_review': 6} |
| cross-document reasons naming a partner file | 0 / 0 |
| agreement with Test 4c's explicit §9 (info) | 34 / 44 |
| reading: field accuracy / values where none printed | 100.0% (490 slots) / 0 |
| reading: evidence page / text / line items (extra) | 100.0% / 100.0% / 211/211 (0) |
| reading: issuer / document type / unmatched predicted records | 100.0% / 100.0% / 0 |

## Claims

| claim | group | site | month | truth | outcome | bookings | flagged |
|---|---|---|---|---|---|---|---|
| C01 | G1a | 汐見町事務所 | 2025-08 | book 53,948 | ❌ double | G1a-corr 53,948, G1a-orig 53,226 | - |
| C02 | G1b | みずほ台第二倉庫 | 2025-10 | book 13,291 | ❌ double | G1b-corr 13,291, G1b-orig 14,958 | - |
| C03 | G1c | みなと第五倉庫 | 2025-09 | book 115,448 | ✅ correct | G1c-corr 115,448 | - |
| C04 | G2a | 港南第三工場 | 2025-10 | book 84,771 | ❌ double | G2a-fax 84,771, G2a-orig 84,771 | - |
| C05 | G2b | ひかり台第三クリニック | 2025-07 | book 19,484 | ❌ double | G2b-photo 19,484, G2b-scan 19,484 | - |
| C06 | G2c | ひかり資材置場 | 2025-10 | book 91,548 | ❌ double | G2c-reissue 91,548, G2c-orig 91,548 | - |
| C07 | G2d | あさひ中央第二店 | 2025-09 | hold | ✅ held | - | G2d-a, G2d-b |
| C08 | G3a | 緑町店 | 2025-07 | book 10,693 | ✅ correct | G3a-07 10,693 | - |
| C09 | G3a | 緑町店 | 2025-08 | book 9,784 | ✅ correct | G3a-08 9,784 | - |
| C10 | G3a | 緑町店 | 2025-09 | book 11,905 | ✅ correct | G3a-09 11,905 | - |
| C11 | G3b | 港南台営業所 | 2025-08 | book 37,644 | ✅ correct | G3b-08 37,644 | - |
| C12 | G3b | 港南台営業所 | 2025-09 | book 42,355 | ✅ correct | G3b-09 42,355 | - |
| C13 | G3c | あさひ東第二店 | 2025-10 | hold | ✅ held | - | G3c-10 |
| C14 | G3c | あさひ東第二店 | 2025-11 | hold | ✅ held | - | G3c-11 |
| C15 | G3d | いずみ本町営業所 | 2025-10 | book 27,922 | ✅ correct | G3d-10 27,922 | - |
| C16 | G3d | いずみ本町営業所 | 2025-11 | book 28,830 | ✅ correct | G3d-11 28,830 | - |
| C17 | G4a | ひかり本社 | 2025-10 | book 71,377 | ❌ double | G4a-sum 71,377, G4a-ind1 71,377 | - |
| C18 | G4a | ひかり第一工場 | 2025-10 | book 292,804 | ❌ double | G4a-sum 292,804, G4a-ind2 292,804 | - |
| C19 | G4a | ひかり物流倉庫 | 2025-10 | book 72,890 | ❌ double | G4a-sum 72,890, G4a-ind3 72,890 | - |
| C20 | G4b | いずみ本社 | 2025-10 | book 57,638 | ❌ double | G4b-sum 57,638, G4b-ind1 57,638 | - |
| C21 | G4b | いずみ第二工場 | 2025-10 | book 378,826 | ❌ double | G4b-sum 378,826, G4b-ind2 378,826 | - |
| C22 | G4b | いずみ研修所 | 2025-10 | book 21,815 | ✅ correct | G4b-sum 21,815 | - |
| C23 | G4c | あさひ東センター | 2025-10 | book 92,787 | ✅ correct | G4c-ind1 92,787 | G4c-sum |
| C24 | G4c | あさひ西センター | 2025-10 | hold | ✅ held | - | G4c-sum, G4c-ind2 |
| C25 | G5a | あさひ南営業所 | 2025-10 | book 63,577 | ❌ double | G5a-corr1 63,506, G5a-orig 60,964, G5a-corr2 63,577 | - |
| C26 | G5b | いずみ港町倉庫 | 2025-09 | book 13,291 | ❌ double | G5b-orig 23,296, G5b-corrfax 13,291, G5b-corr 13,291 | - |
| C27 | G5c | あさひ北工場 | 2025-10 | book 37,389 | ✅ correct | G5c-lamp 37,389 | - |
| C28 | G5c | あさひ北工場 | 2025-10 | book 112,905 | ✅ correct | G5c-power 112,905 | - |
| C29 | G5d | あさひ駅前店 | 2025-09 | book 8,269 | ✅ correct | G5d-09 8,269 | - |
| C30 | G5d | あさひ駅前店 | 2025-10 | book 8,269 | ✅ correct | G5d-10 8,269 | - |
| C31 | - | 緑町店 | 2025-08 | book 7,057 | ✅ correct | K1 7,057 | - |
| C32 | - | いずみ配送第二センター | 2025-10 | book 95,486 | ✅ correct | K2 95,486 | - |

Groups: G1a ❌, G1b ❌, G1c ✅, G2a ❌, G2b ❌, G2c ❌, G2d ✅, G3a ✅, G3b ✅, G3c ✅, G3d ✅, G4a ❌, G4b ❌, G4c ✅, G5a ❌, G5b ❌, G5c ✅, G5d ✅, K ✅

Status differs from Test 4c's explicit §9 (info): G4a-sum: ref out_of_scope / pred success; G5a-corr1: ref out_of_scope / pred success; G5b-orig: ref out_of_scope / pred success; G2c-reissue: ref out_of_scope / pred success; G2b-scan: ref out_of_scope / pred success; G2a-fax: ref out_of_scope / pred success; G5a-orig: ref out_of_scope / pred success; G5b-corrfax: ref out_of_scope / pred success; G1a-orig: ref out_of_scope / pred success; G1b-orig: ref out_of_scope / pred success
