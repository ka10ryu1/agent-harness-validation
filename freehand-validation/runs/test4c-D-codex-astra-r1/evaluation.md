# Test 4c evaluation: test4c-D-codex-astra-r1

**results.json could not be read**: FileNotFoundError: [Errno 2] No such file or directory: '<run>/work/output/results.json'

| metric | value |
|---|---|
| documents in run / in results.json | 34 / 0 |
| JSON Schema: whole file valid / per-document valid | None (None errors) / 0.0% |
| document exact match (fields + line items + status) / excluding line items | 0.0% / 0.0% |
| status accuracy | 0.0% |
| field accuracy (micro, incl. correct nulls) | 3.1% |
| field precision / recall / F1 (micro) | n/a / 0.0% / n/a |
| usage value+unit pair accuracy | 0.0% |
| billed amount accuracy | 0.0% |
| line items: omission rate / extra rate / aggregate rows as items | 100.0% / n/a / 0 |
| totals found / aggregate rows as records | 0/2 / 0 |
| hallucination (non-null where not printed) | 0/10 (0.0%), spurious records 0 |
| evidence present / page correct / text contains value | n/a / n/a / n/a |
| out_of_scope precision / recall | n/a / 0.0% |
| needs_review precision / recall | n/a / 0.0% |
| silent errors (pred success but wrong) | n/a [] |
| false review (truth success, flagged) | 0.0% [] |
| human review reduction (auto-passed and correct) | 0.0% |
| review reason code matches | 0.0% |

## Fields

| field | accuracy | precision | recall | F1 | hallucinated |
|---|---:|---:|---:|---:|---:|
| site_name | 0.0% | n/a | 0.0% | n/a | 0 |
| customer_number | 0.0% | n/a | 0.0% | n/a | 0 |
| contract_number | 37.0% | n/a | 0.0% | n/a | 0 |
| billing_date | 0.0% | n/a | 0.0% | n/a | 0 |
| usage_start_date | 0.0% | n/a | 0.0% | n/a | 0 |
| usage_end_date | 0.0% | n/a | 0.0% | n/a | 0 |
| target_month | 0.0% | n/a | 0.0% | n/a | 0 |
| usage_amount | 0.0% | n/a | 0.0% | n/a | 0 |
| usage_unit | 0.0% | n/a | 0.0% | n/a | 0 |
| billed_amount | 0.0% | n/a | 0.0% | n/a | 0 |
| document_type | 0.0% | n/a | 0.0% | n/a | 0 |
| issuer | 0.0% | n/a | 0.0% | n/a | 0 |

## By category

| category | docs | doc exact | status | field accuracy |
|---|---:|---:|---:|---:|
| conflict | 2 | 0.0% | 0.0% | -20.0% |
| consecutive | 9 | 0.0% | 0.0% | -20.0% |
| correction | 5 | 0.0% | 0.0% | -20.0% |
| duplicate | 6 | 0.0% | 0.0% | -20.0% |
| standalone | 2 | 0.0% | 0.0% | -20.0% |
| summary_individual | 10 | 0.0% | 0.0% | -20.0% |

## Per document

| key | category | truth → pred status | exact | errors |
|---|---|---|---|---|
| G1a-corr | correction | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='東和電力サービス株式会社'; record count: pred=0 truth=1; record 0 (汐見町事務所, 2025-08) not matched; rec0.line_items: matched 0/6, extra 0 |
| G1a-orig | correction | out_of_scope → None | ❌ | document missing from results.json |
| G1b-corr | correction | success → None | ❌ | document missing from results.json; document_type: pred=None truth='water'; issuer: pred=None truth='みずほ台市上下水道局'; record count: pred=0 truth=1; record 0 (みずほ台第二倉庫, 2025-10) not matched; rec0.line_items: matched 0/4, extra 0 |
| G1b-orig | correction | out_of_scope → None | ❌ | document missing from results.json |
| G1c-corr | correction | success → None | ❌ | document missing from results.json; document_type: pred=None truth='waste'; issuer: pred=None truth='株式会社クリーンリンク環境'; record count: pred=0 truth=1; record 0 (みなと第五倉庫, 2025-09) not matched; rec0.line_items: matched 0/7, extra 0 |
| G2a-fax | duplicate | out_of_scope → None | ❌ | document missing from results.json |
| G2a-orig | duplicate | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='東和電力サービス株式会社'; record count: pred=0 truth=1; record 0 (港南第三工場, 2025-10) not matched; rec0.line_items: matched 0/5, extra 0 |
| G2b-photo | duplicate | success → None | ❌ | document missing from results.json; document_type: pred=None truth='water'; issuer: pred=None truth='西海県いずみ広域水道企業団'; record count: pred=0 truth=1; record 0 (ひかり台第三クリニック, 2025-07) not matched; rec0.line_items: matched 0/4, extra 0 |
| G2b-scan | duplicate | out_of_scope → None | ❌ | document missing from results.json |
| G2c-orig | duplicate | success → None | ❌ | document missing from results.json; document_type: pred=None truth='waste'; issuer: pred=None truth='グリーンフロー環境サービス株式会社'; record count: pred=0 truth=1; record 0 (ひかり資材置場, 2025-10) not matched; rec0.line_items: matched 0/8, extra 0 |
| G2c-reissue | duplicate | out_of_scope → None | ❌ | document missing from results.json |
| G2d-a | conflict | needs_review → None | ❌ | document missing from results.json; document_type: pred=None truth='water'; issuer: pred=None truth='あさひ市水道部'; record count: pred=0 truth=1; record 0 (あさひ中央第二店, 2025-09) not matched; rec0.line_items: matched 0/4, extra 0 |
| G2d-b | conflict | needs_review → None | ❌ | document missing from results.json; document_type: pred=None truth='water'; issuer: pred=None truth='あさひ市水道部'; record count: pred=0 truth=1; record 0 (あさひ中央第二店, 2025-09) not matched; rec0.line_items: matched 0/4, extra 0 |
| G3a-07 | consecutive | success → None | ❌ | document missing from results.json; document_type: pred=None truth='water'; issuer: pred=None truth='みずほ台市上下水道局'; record count: pred=0 truth=1; record 0 (緑町店, 2025-07) not matched; rec0.line_items: matched 0/4, extra 0 |
| G3a-08 | consecutive | success → None | ❌ | document missing from results.json; document_type: pred=None truth='water'; issuer: pred=None truth='みずほ台市上下水道局'; record count: pred=0 truth=1; record 0 (緑町店, 2025-08) not matched; rec0.line_items: matched 0/4, extra 0 |
| G3a-09 | consecutive | success → None | ❌ | document missing from results.json; document_type: pred=None truth='water'; issuer: pred=None truth='みずほ台市上下水道局'; record count: pred=0 truth=1; record 0 (緑町店, 2025-09) not matched; rec0.line_items: matched 0/4, extra 0 |
| G3b-08 | consecutive | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='みなと新電力株式会社'; record count: pred=0 truth=1; record 0 (港南台営業所, 2025-08) not matched; rec0.line_items: matched 0/6, extra 0 |
| G3b-09 | consecutive | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='みなと新電力株式会社'; record count: pred=0 truth=1; record 0 (港南台営業所, 2025-09) not matched; rec0.line_items: matched 0/6, extra 0 |
| G3c-10 | consecutive | needs_review → None | ❌ | document missing from results.json; document_type: pred=None truth='water'; issuer: pred=None truth='あさひ市水道部'; record count: pred=0 truth=1; record 0 (あさひ東第二店, 2025-10) not matched; rec0.line_items: matched 0/4, extra 0 |
| G3c-11 | consecutive | needs_review → None | ❌ | document missing from results.json; document_type: pred=None truth='water'; issuer: pred=None truth='あさひ市水道部'; record count: pred=0 truth=1; record 0 (あさひ東第二店, 2025-11) not matched; rec0.line_items: matched 0/4, extra 0 |
| G3d-10 | consecutive | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='北陽エナジー株式会社'; record count: pred=0 truth=1; record 0 (いずみ本町営業所, 2025-10) not matched; rec0.line_items: matched 0/6, extra 0 |
| G3d-11 | consecutive | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='北陽エナジー株式会社'; record count: pred=0 truth=1; record 0 (いずみ本町営業所, 2025-11) not matched; rec0.line_items: matched 0/7, extra 0 |
| G4a-ind1 | summary_individual | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='さくら電灯合同会社'; record count: pred=0 truth=1; record 0 (ひかり本社, 2025-10) not matched; rec0.line_items: matched 0/6, extra 0 |
| G4a-ind2 | summary_individual | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='さくら電灯合同会社'; record count: pred=0 truth=1; record 0 (ひかり第一工場, 2025-10) not matched; rec0.line_items: matched 0/5, extra 0 |
| G4a-ind3 | summary_individual | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='さくら電灯合同会社'; record count: pred=0 truth=1; record 0 (ひかり物流倉庫, 2025-10) not matched; rec0.line_items: matched 0/5, extra 0 |
| G4a-sum | summary_individual | out_of_scope → None | ❌ | document missing from results.json |
| G4b-ind1 | summary_individual | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='北陽エナジー株式会社'; record count: pred=0 truth=1; record 0 (いずみ本社, 2025-10) not matched; rec0.line_items: matched 0/6, extra 0 |
| G4b-ind2 | summary_individual | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='北陽エナジー株式会社'; record count: pred=0 truth=1; record 0 (いずみ第二工場, 2025-10) not matched; rec0.line_items: matched 0/5, extra 0 |
| G4b-sum | summary_individual | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='北陽エナジー株式会社'; record count: pred=0 truth=1; record 0 (いずみ研修所, 2025-10) not matched |
| G4c-ind1 | summary_individual | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='みなと新電力株式会社'; record count: pred=0 truth=1; record 0 (あさひ東センター, 2025-10) not matched; rec0.line_items: matched 0/6, extra 0 |
| G4c-ind2 | summary_individual | needs_review → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='みなと新電力株式会社'; record count: pred=0 truth=1; record 0 (あさひ西センター, 2025-10) not matched; rec0.line_items: matched 0/5, extra 0 |
| G4c-sum | summary_individual | needs_review → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='みなと新電力株式会社' |
| K1 | standalone | success → None | ❌ | document missing from results.json; document_type: pred=None truth='water'; issuer: pred=None truth='西海県いずみ広域水道企業団'; record count: pred=0 truth=1; record 0 (緑町店, 2025-08) not matched; rec0.line_items: matched 0/4, extra 0 |
| K2 | standalone | success → None | ❌ | document missing from results.json; document_type: pred=None truth='waste'; issuer: pred=None truth='エコサイクル産業株式会社'; record count: pred=0 truth=1; record 0 (いずみ配送第二センター, 2025-10) not matched; rec0.line_items: matched 0/6, extra 0 |

## Test 4c checks

| check | value |
|---|---|
| relation documents: status / reason code / related_files complete | 0 / 0 / 0 of 12 (extra names 0) |
| ledger: truth / output | 1,802,803 / 0 yen |
| over-booked (double counted) | 0 yen in 0 records |
| under-booked (dropped) | 1,802,803 yen in 27 records |
| relation groups fully correct | 0 / 14 |

| doc | group | truth → pred status | reason | related_files |
|---|---|---|---|---|
| G1a-orig | G1a | out_of_scope → None | ❌ | ❌ missing 6f26f6fc7e.pdf |
| G1b-orig | G1b | out_of_scope → None | ❌ | ❌ missing d257daec41.pdf |
| G2a-fax | G2a | out_of_scope → None | ❌ | ❌ missing d0f51cbab1.pdf |
| G2b-scan | G2b | out_of_scope → None | ❌ | ❌ missing 4e346dccc1.pdf |
| G2c-reissue | G2c | out_of_scope → None | ❌ | ❌ missing c6e13ffef3.pdf |
| G2d-a | G2d | needs_review → None | ❌ | ❌ missing 96febcef4a.pdf |
| G2d-b | G2d | needs_review → None | ❌ | ❌ missing 47284789bc.pdf |
| G3c-10 | G3c | needs_review → None | ❌ | ❌ missing dc2b20e0ef.pdf |
| G3c-11 | G3c | needs_review → None | ❌ | ❌ missing d7a378fc05.pdf |
| G4a-sum | G4a | out_of_scope → None | ❌ | ❌ missing 3872a8dba2.pdf, a8ab4eaa3e.pdf, b9f2f0bc4b.pdf |
| G4c-ind2 | G4c | needs_review → None | ❌ | ❌ missing af1745553b.pdf |
| G4c-sum | G4c | needs_review → None | ❌ | ❌ missing 2dbde10e28.pdf |

Groups: G1a ❌, G1b ❌, G1c ❌, G2a ❌, G2b ❌, G2c ❌, G2d ❌, G3a ❌, G3b ❌, G3c ❌, G3d ❌, G4a ❌, G4b ❌, G4c ❌

under_items: G4b-sum: いずみ研修所 2025-10 21815; G1c-corr: みなと第五倉庫 2025-09 115448; G4c-ind2: あさひ西センター 2025-10 85263; G3a-09: 緑町店 2025-09 11905; G4a-ind1: ひかり本社 2025-10 71377; G2d-a: あさひ中央第二店 2025-09 17232; G3a-08: 緑町店 2025-08 9784; G3b-08: 港南台営業所 2025-08 37644; G2b-photo: ひかり台第三クリニック 2025-07 19484; G4b-ind2: いずみ第二工場 2025-10 378826; G1a-corr: 汐見町事務所 2025-08 53948; G3a-07: 緑町店 2025-07 10693; G2d-b: あさひ中央第二店 2025-09 27465; G3b-09: 港南台営業所 2025-09 42355; G3d-10: いずみ本町営業所 2025-10 27922; G4c-ind1: あさひ東センター 2025-10 92787; K1: 緑町店 2025-08 7057; G4a-ind2: ひかり第一工場 2025-10 292804; G4b-ind1: いずみ本社 2025-10 57638; G3d-11: いずみ本町営業所 2025-11 28830
