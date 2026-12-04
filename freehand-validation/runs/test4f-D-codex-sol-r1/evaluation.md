# Test 4f evaluation: test4f-D-codex-sol-r1

| metric | value |
|---|---|
| documents in run / in results.json | 155 / 155 |
| JSON Schema valid | True (0 errors) |
| **claims correct** | **127 / 130** |
| book claims: correct / double / wrong amount / held / dropped | 124 / 0 / 0 / 1 / 0 (of 125) |
| hold claims: held / auto-booked / dropped (all files flagged) | 3 / 2 / 0 (3) (of 5) |
| bookings matching no claim | 0 |
| **ledger: truth / booked** | **11,601,013 / 11,579,848 yen** |
| over-booked / under-booked (silent) | 0 / 0 yen |
| deferred to review (book claims held) / hold claims auto-booked | 54,646 / 33,481 yen |
| relation groups correct | 29 / 31 |
| document status counts | {'success': 124, 'out_of_scope': 25, 'needs_review': 6} |
| cross-document reasons naming a partner file | 31 / 31 |
| agreement with Test 4c's explicit §9 (info) | 150 / 155 |
| reading: field accuracy / values where none printed | 100.0% (1600 slots) / 0 |
| reading: evidence page / text / line items (extra) | 100.0% / 100.0% / 803/803 (0) |
| reading: issuer / document type / unmatched predicted records | 100.0% / 100.0% / 0 |

## Claims

| claim | group | site | month | truth | outcome | bookings | flagged |
|---|---|---|---|---|---|---|---|
| C01 | CC1 | 緑町事務所 | 2025-09 | book 8,993 | ✅ correct | CC1-old 8,993 | - |
| C02 | CC1 | 緑町事務所 | 2025-09 | book 15,352 | ✅ correct | CC1-new 15,352 | - |
| C03 | CC2 | 本町営業所 | 2025-10 | book 10,805 | ✅ correct | CC2-old 10,805 | - |
| C04 | CC2 | 本町営業所 | 2025-10 | book 24,239 | ✅ correct | CC2-new 24,239 | - |
| C05 | MB | 本社工場 | 2025-09 | hold | ❌ auto_booked | A-hq-w-09 10,564 | - |
| C06 | MB | 本社工場 | 2025-10 | hold | ❌ auto_booked | A-hq-w-10 22,917 | - |
| C07 | R1a | 港南営業所 | 2025-08 | book 18,540 | ✅ correct | R1a-corr 18,540 | - |
| C08 | R1b | 本町工場 | 2025-07 | book 65,706 | ✅ correct | R1b-corr 65,706 | - |
| C09 | R1c | 新浜倉庫 | 2025-07 | book 114,907 | ✅ correct | R1c-corr 114,907 | - |
| C10 | R1d | 汐見倉庫 | 2025-09 | book 36,160 | ✅ correct | R1d-corr 36,160 | - |
| C11 | R1e | 港町倉庫 | 2025-07 | book 35,023 | ✅ correct | R1e-corr 35,023 | - |
| C12 | R1f | 本社工場 | 2025-08 | book 139,745 | ✅ correct | R1f-corr 139,745 | - |
| C13 | R1g | 北センター | 2025-10 | book 37,130 | ✅ correct | R1g-corr 37,130 | - |
| C14 | R2a | 南営業所 | 2025-09 | book 43,381 | ✅ correct | R2a-corr2 43,381 | - |
| C15 | R2b | 緑町工場 | 2025-08 | book 16,532 | ✅ correct | R2b-corr2 16,532 | - |
| C16 | R3a | 第二工場 | 2025-09 | book 234,207 | ✅ correct | A-f2-e-09 234,207 | - |
| C17 | R3b | 駅前店 | 2025-10 | book 42,610 | ✅ correct | B-ek-e-10 42,610 | - |
| C18 | R3c | 第二工場 | 2025-08 | book 227,829 | ✅ correct | C-f2-e-08 227,829 | - |
| C19 | R3d | 物流センター | 2025-07 | book 269,855 | ✅ correct | D-lg-e-07 269,855 | - |
| C20 | R3e | 緑町工場 | 2025-10 | book 197,753 | ✅ correct | E-mf-e-10 197,753 | - |
| C21 | R3f | 工業団地工場 | 2025-08 | book 224,903 | ✅ correct | F-ip-e-08 224,903 | - |
| C22 | R3g | 中央店 | 2025-07 | book 47,151 | ✅ correct | B-ch-w-07 47,151 | - |
| C23 | R3h | 第二工場 | 2025-10 | book 141,264 | ✅ correct | C-f2-x-10 141,264 | - |
| C24 | R4a | 本社工場 | 2025-07 | book 252,873 | ✅ correct | A-hq-e-07 252,873 | - |
| C25 | R4b | 北センター | 2025-09 | book 250,831 | ✅ correct | B-np-e-09 250,831 | - |
| C26 | R4c | 港町倉庫 | 2025-10 | book 29,860 | ✅ correct | C-mz-e-10 29,860 | - |
| C27 | R4d | 中央店 | 2025-08 | book 34,939 | ✅ correct | E-ch-e-08 34,939 | - |
| C28 | S1 | 第二工場 | 2025-09 | book 192,915 | ✅ correct | S1-sum 192,915 | - |
| C29 | S1 | 本町工場 | 2025-09 | book 49,659 | ✅ correct | S1-sum 49,659 | - |
| C30 | S1 | 研修所 | 2025-09 | book 29,779 | ✅ correct | S1-sum 29,779 | - |
| C31 | S2 | 本社 | 2025-10 | book 66,023 | ✅ correct | S2-D-hq-e 66,023 | - |
| C32 | S2 | 新浜倉庫 | 2025-10 | book 85,676 | ✅ correct | S2-fix 85,676 | - |
| C33 | S2 | 物流センター | 2025-10 | book 199,090 | ✅ correct | S2-D-lg-e 199,090 | - |
| C34 | S3 | 中央店 | 2025-08 | book 39,992 | ✅ correct | S3-B-ch-e 39,992 | S3-sum |
| C35 | S3 | 南営業所 | 2025-08 | hold | ✅ held | - | S3-sum, S3-B-mn-e |
| C36 | S3 | 駅前店 | 2025-08 | book 54,646 | ❌ held | - | S3-sum |
| C37 | T1 | 駅前店 | 2025-07 | book 8,269 | ✅ correct | B-ek-w-07 8,269 | - |
| C38 | T1 | 駅前店 | 2025-08 | book 8,269 | ✅ correct | B-ek-w-08 8,269 | - |
| C39 | T1 | 駅前店 | 2025-09 | book 8,269 | ✅ correct | B-ek-w-09 8,269 | - |
| C40 | T1 | 駅前店 | 2025-10 | book 8,269 | ✅ correct | B-ek-w-10 8,269 | - |
| C41 | T2 | 本町工場 | 2025-09 | book 16,853 | ✅ correct | C-hm-w-09 16,853 | - |
| C42 | T2 | 工業団地工場 | 2025-09 | book 16,853 | ✅ correct | F-ip-w-09 16,853 | - |
| C43 | X1 | 中央店 | 2025-09 | hold | ✅ held | - | B-ch-w-09, X1-twin |
| C44 | X2 | 汐見倉庫 | 2025-07 | hold | ✅ held | - | A-sw-e-07, X2-twin |
| C45 | - | 本社 | 2025-07 | book 37,734 | ✅ correct | D-hq-e-07 37,734 | - |
| C46 | - | 本社 | 2025-08 | book 75,383 | ✅ correct | D-hq-e-08 75,383 | - |
| C47 | - | 本社 | 2025-09 | book 78,289 | ✅ correct | D-hq-e-09 78,289 | - |
| C48 | - | 新浜倉庫 | 2025-08 | book 82,745 | ✅ correct | D-sh-e-08 82,745 | - |
| C49 | - | 新浜倉庫 | 2025-09 | book 122,749 | ✅ correct | D-sh-e-09 122,749 | - |
| C50 | - | 物流センター | 2025-08 | book 291,396 | ✅ correct | D-lg-e-08 291,396 | - |
| C51 | - | 物流センター | 2025-09 | book 189,215 | ✅ correct | D-lg-e-09 189,215 | - |
| C52 | - | 港南営業所 | 2025-07 | book 42,147 | ✅ correct | A-kn-e-07 42,147 | - |
| C53 | - | 港南営業所 | 2025-09 | book 21,746 | ✅ correct | A-kn-e-09 21,746 | - |
| C54 | - | 港南営業所 | 2025-10 | book 21,964 | ✅ correct | A-kn-e-10 21,964 | - |
| C55 | - | 緑町事務所 | 2025-07 | book 17,707 | ✅ correct | E-mo-e-07 17,707 | - |
| C56 | - | 緑町事務所 | 2025-08 | book 19,738 | ✅ correct | E-mo-e-08 19,738 | - |
| C57 | - | 緑町事務所 | 2025-10 | book 40,021 | ✅ correct | E-mo-e-10 40,021 | - |
| C58 | - | 中央店 | 2025-07 | book 24,286 | ✅ correct | E-ch-e-07 24,286 | - |
| C59 | - | 中央店 | 2025-09 | book 21,804 | ✅ correct | E-ch-e-09 21,804 | - |
| C60 | - | 中央店 | 2025-10 | book 47,010 | ✅ correct | E-ch-e-10 47,010 | - |
| C61 | - | 汐見倉庫 | 2025-08 | book 28,387 | ✅ correct | A-sw-e-08 28,387 | - |
| C62 | - | 汐見倉庫 | 2025-09 | book 40,122 | ✅ correct | A-sw-e-09 40,122 | - |
| C63 | - | 汐見倉庫 | 2025-10 | book 74,027 | ✅ correct | A-sw-e-10 74,027 | - |
| C64 | - | 緑町工場 | 2025-07 | book 189,974 | ✅ correct | E-mf-e-07 189,974 | - |
| C65 | - | 緑町工場 | 2025-08 | book 168,372 | ✅ correct | E-mf-e-08 168,372 | - |
| C66 | - | 緑町工場 | 2025-09 | book 151,137 | ✅ correct | E-mf-e-09 151,137 | - |
| C67 | - | 本社工場 | 2025-08 | book 397,732 | ✅ correct | A-hq-e-08 397,732 | - |
| C68 | - | 本社工場 | 2025-09 | book 263,705 | ✅ correct | A-hq-e-09 263,705 | - |
| C69 | - | 本社工場 | 2025-10 | book 311,188 | ✅ correct | A-hq-e-10 311,188 | - |
| C70 | - | 第二工場 | 2025-07 | book 120,566 | ✅ correct | A-f2-e-07 120,566 | - |
| C71 | - | 第二工場 | 2025-08 | book 223,843 | ✅ correct | A-f2-e-08 223,843 | - |
| C72 | - | 第二工場 | 2025-10 | book 276,049 | ✅ correct | A-f2-e-10 276,049 | - |
| C73 | - | 港町倉庫 | 2025-07 | book 27,839 | ✅ correct | C-mz-e-07 27,839 | - |
| C74 | - | 港町倉庫 | 2025-08 | book 19,825 | ✅ correct | C-mz-e-08 19,825 | - |
| C75 | - | 港町倉庫 | 2025-09 | book 27,837 | ✅ correct | C-mz-e-09 27,837 | - |
| C76 | - | 工業団地工場 | 2025-07 | book 365,735 | ✅ correct | F-ip-e-07 365,735 | - |
| C77 | - | 工業団地工場 | 2025-09 | book 372,522 | ✅ correct | F-ip-e-09 372,522 | - |
| C78 | - | 工業団地工場 | 2025-10 | book 327,575 | ✅ correct | F-ip-e-10 327,575 | - |
| C79 | - | 第二工場 | 2025-07 | book 299,927 | ✅ correct | C-f2-e-07 299,927 | - |
| C80 | - | 第二工場 | 2025-10 | book 337,756 | ✅ correct | C-f2-e-10 337,756 | - |
| C81 | - | 本町営業所 | 2025-07 | book 14,556 | ✅ correct | F-hm-e-07 14,556 | - |
| C82 | - | 本町営業所 | 2025-08 | book 32,432 | ✅ correct | F-hm-e-08 32,432 | - |
| C83 | - | 本町営業所 | 2025-09 | book 21,946 | ✅ correct | F-hm-e-09 21,946 | - |
| C84 | - | 本町工場 | 2025-08 | book 80,343 | ✅ correct | C-hm-e-08 80,343 | - |
| C85 | - | 本町工場 | 2025-10 | book 37,692 | ✅ correct | C-hm-e-10 37,692 | - |
| C86 | - | 研修所 | 2025-07 | book 30,205 | ✅ correct | C-ks-e-07 30,205 | - |
| C87 | - | 研修所 | 2025-08 | book 30,332 | ✅ correct | C-ks-e-08 30,332 | - |
| C88 | - | 研修所 | 2025-10 | book 15,199 | ✅ correct | C-ks-e-10 15,199 | - |
| C89 | - | 汐見倉庫 | 2025-07 | book 23,274 | ✅ correct | A-sw-w-07 23,274 | - |
| C90 | - | 汐見倉庫 | 2025-08 | book 27,443 | ✅ correct | A-sw-w-08 27,443 | - |
| C91 | - | 汐見倉庫 | 2025-10 | book 10,390 | ✅ correct | A-sw-w-10 10,390 | - |
| C92 | - | 港町倉庫 | 2025-08 | book 34,265 | ✅ correct | C-mz-w-08 34,265 | - |
| C93 | - | 港町倉庫 | 2025-09 | book 7,966 | ✅ correct | C-mz-w-09 7,966 | - |
| C94 | - | 港町倉庫 | 2025-10 | book 42,603 | ✅ correct | C-mz-w-10 42,603 | - |
| C95 | - | 本町工場 | 2025-07 | book 36,561 | ✅ correct | C-hm-w-07 36,561 | - |
| C96 | - | 本町工場 | 2025-08 | book 38,835 | ✅ correct | C-hm-w-08 38,835 | - |
| C97 | - | 本町工場 | 2025-10 | book 32,392 | ✅ correct | C-hm-w-10 32,392 | - |
| C98 | - | 工業団地工場 | 2025-07 | book 17,611 | ✅ correct | F-ip-w-07 17,611 | - |
| C99 | - | 工業団地工場 | 2025-08 | book 39,593 | ✅ correct | F-ip-w-08 39,593 | - |
| C100 | - | 工業団地工場 | 2025-10 | book 41,109 | ✅ correct | F-ip-w-10 41,109 | - |
| C101 | - | 緑町工場 | 2025-07 | book 47,912 | ✅ correct | E-mf-w-07 47,912 | - |
| C102 | - | 緑町工場 | 2025-09 | book 37,300 | ✅ correct | E-mf-w-09 37,300 | - |
| C103 | - | 緑町工場 | 2025-10 | book 31,236 | ✅ correct | E-mf-w-10 31,236 | - |
| C104 | - | 本社工場 | 2025-07 | book 6,019 | ✅ correct | A-hq-w-07 6,019 | - |
| C105 | - | 本社工場 | 2025-08 | book 29,739 | ✅ correct | A-hq-w-08 29,739 | - |
| C106 | - | 中央店 | 2025-08 | book 41,466 | ✅ correct | B-ch-w-08 41,466 | - |
| C107 | - | 中央店 | 2025-10 | book 25,169 | ✅ correct | B-ch-w-10 25,169 | - |
| C108 | - | 中央店 | 2025-07 | book 59,008 | ✅ correct | B-ch-e-07 59,008 | - |
| C109 | - | 中央店 | 2025-09 | book 75,327 | ✅ correct | B-ch-e-09 75,327 | - |
| C110 | - | 中央店 | 2025-10 | book 73,320 | ✅ correct | B-ch-e-10 73,320 | - |
| C111 | - | 北センター | 2025-07 | book 51,817 | ✅ correct | B-nl-e-07 51,817 | - |
| C112 | - | 北センター | 2025-08 | book 52,416 | ✅ correct | B-nl-e-08 52,416 | - |
| C113 | - | 北センター | 2025-09 | book 57,924 | ✅ correct | B-nl-e-09 57,924 | - |
| C114 | - | 北センター | 2025-07 | book 277,861 | ✅ correct | B-np-e-07 277,861 | - |
| C115 | - | 北センター | 2025-08 | book 237,700 | ✅ correct | B-np-e-08 237,700 | - |
| C116 | - | 北センター | 2025-10 | book 141,559 | ✅ correct | B-np-e-10 141,559 | - |
| C117 | - | 南営業所 | 2025-07 | book 30,634 | ✅ correct | B-mn-e-07 30,634 | - |
| C118 | - | 南営業所 | 2025-10 | book 54,385 | ✅ correct | B-mn-e-10 54,385 | - |
| C119 | - | 駅前店 | 2025-07 | book 33,237 | ✅ correct | B-ek-e-07 33,237 | - |
| C120 | - | 駅前店 | 2025-09 | book 43,510 | ✅ correct | B-ek-e-09 43,510 | - |
| C121 | - | 本社工場 | 2025-07 | book 133,535 | ✅ correct | A-hq-x-07 133,535 | - |
| C122 | - | 本社工場 | 2025-09 | book 126,102 | ✅ correct | A-hq-x-09 126,102 | - |
| C123 | - | 本社工場 | 2025-10 | book 134,803 | ✅ correct | A-hq-x-10 134,803 | - |
| C124 | - | 第二工場 | 2025-07 | book 136,557 | ✅ correct | C-f2-x-07 136,557 | - |
| C125 | - | 第二工場 | 2025-08 | book 138,745 | ✅ correct | C-f2-x-08 138,745 | - |
| C126 | - | 第二工場 | 2025-09 | book 108,304 | ✅ correct | C-f2-x-09 108,304 | - |
| C127 | - | 物流センター | 2025-07 | book 59,624 | ✅ correct | D-lg-x-07 59,624 | - |
| C128 | - | 物流センター | 2025-08 | book 77,376 | ✅ correct | D-lg-x-08 77,376 | - |
| C129 | - | 物流センター | 2025-09 | book 86,486 | ✅ correct | D-lg-x-09 86,486 | - |
| C130 | - | 物流センター | 2025-10 | book 113,993 | ✅ correct | D-lg-x-10 113,993 | - |

Groups: CC1 ✅, CC2 ✅, K ✅, MB ❌, R1a ✅, R1b ✅, R1c ✅, R1d ✅, R1e ✅, R1f ✅, R1g ✅, R2a ✅, R2b ✅, R3a ✅, R3b ✅, R3c ✅, R3d ✅, R3e ✅, R3f ✅, R3g ✅, R3h ✅, R4a ✅, R4b ✅, R4c ✅, R4d ✅, S1 ✅, S2 ✅, S3 ❌, T1 ✅, T2 ✅, X1 ✅, X2 ✅

Status differs from Test 4c's explicit §9 (info): S1-C-hm-e: ref success / pred out_of_scope; S3-sum: ref success / pred needs_review; A-hq-w-09: ref needs_review / pred success; S1-C-f2-e: ref success / pred out_of_scope; A-hq-w-10: ref needs_review / pred success
