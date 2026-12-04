# Test 4 evaluation: test4-B-full-r2

**results.json could not be read**: FileNotFoundError: [Errno 2] No such file or directory: '<run>/work/output/results.json'

| metric | value |
|---|---|
| documents in run / in results.json | 30 / 0 |
| JSON Schema: whole file valid / per-document valid | None (None errors) / 0.0% |
| document exact match (fields + line items + status) / excluding line items | 0.0% / 0.0% |
| status accuracy | 0.0% |
| field accuracy (micro, incl. correct nulls) | 15.5% |
| field precision / recall / F1 (micro) | n/a / 0.0% / n/a |
| usage value+unit pair accuracy | 0.0% |
| billed amount accuracy | 0.0% |
| line items: omission rate / extra rate / aggregate rows as items | 100.0% / n/a / 0 |
| totals found / aggregate rows as records | 0/7 / 0 |
| hallucination (non-null where not printed) | 0/97 (0.0%), spurious records 0 |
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
| contract_number | 36.8% | n/a | 0.0% | n/a | 0 |
| billing_date | 42.1% | n/a | 0.0% | n/a | 0 |
| usage_start_date | 42.1% | n/a | 0.0% | n/a | 0 |
| usage_end_date | 42.1% | n/a | 0.0% | n/a | 0 |
| target_month | 3.5% | n/a | 0.0% | n/a | 0 |
| usage_amount | 1.8% | n/a | 0.0% | n/a | 0 |
| usage_unit | 1.8% | n/a | 0.0% | n/a | 0 |
| billed_amount | 0.0% | n/a | 0.0% | n/a | 0 |
| document_type | 0.0% | n/a | 0.0% | n/a | 0 |
| issuer | 0.0% | n/a | 0.0% | n/a | 0 |

## By category

| category | docs | doc exact | status | field accuracy |
|---|---:|---:|---:|---:|
| annual_summary | 3 | 0.0% | 0.0% | -11.2% |
| bimonthly | 2 | 0.0% | 0.0% | n/a |
| handwritten | 3 | 0.0% | 0.0% | -20.0% |
| missing_required | 2 | 0.0% | 0.0% | -20.0% |
| multi_dates | 3 | 0.0% | 0.0% | -20.0% |
| multipage_multisite | 4 | 0.0% | 0.0% | -13.6% |
| rotated_skewed_lowres | 3 | 0.0% | 0.0% | -20.0% |
| scan_only | 5 | 0.0% | 0.0% | -20.0% |
| vector_standard | 5 | 0.0% | 0.0% | -20.0% |

## Per document

| key | category | truth → pred status | exact | errors |
|---|---|---|---|---|
| A1 | annual_summary | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='東和電力サービス株式会社'; record count: pred=0 truth=12; record 0 (みなと本社工場, 2024-04) not matched; record 1 (みなと本社工場, 2024-05) not matched; record 2 (みなと本社工場, 2024-06) not matched; record 3 (みなと本社工場, 2024-07) not matched; record 4 (みなと本社工場, 2024-08) not matched; record 5 (みなと本社工場, 2024-09) not matched; r |
| A2 | annual_summary | success → None | ❌ | document missing from results.json; document_type: pred=None truth='waste'; issuer: pred=None truth='グリーンフロー環境サービス株式会社'; record count: pred=0 truth=12; record 0 (ひかり第一工場, 2025-01) not matched; record 1 (ひかり第一工場, 2025-02) not matched; record 2 (ひかり第一工場, 2025-03) not matched; record 3 (ひかり第一工場, 2025-04) not matched; record 4 (ひかり第一工場, 2025-05) not matched; record 5 (ひかり第一工場, 2025-06) not matched; re |
| A3 | annual_summary | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='北陽エナジー株式会社'; record count: pred=0 truth=1; record 0 (いずみ製造棟, 2025-12) not matched; rec0.line_items: matched 0/5, extra 0 |
| B1 | bimonthly | out_of_scope → None | ❌ | document missing from results.json |
| B2 | bimonthly | out_of_scope → None | ❌ | document missing from results.json |
| D1 | multi_dates | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='東和電力サービス株式会社'; record count: pred=0 truth=1; record 0 (あさひ支店, 2025-08) not matched; rec0.line_items: matched 0/6, extra 0 |
| D2 | multi_dates | success → None | ❌ | document missing from results.json; document_type: pred=None truth='water'; issuer: pred=None truth='西海県いずみ広域水道企業団'; record count: pred=0 truth=1; record 0 (ひかり台クリニック, 2025-09) not matched; rec0.line_items: matched 0/4, extra 0 |
| D3 | multi_dates | success → None | ❌ | document missing from results.json; document_type: pred=None truth='waste'; issuer: pred=None truth='株式会社クリーンリンク環境'; record count: pred=0 truth=1; record 0 (みなと第三倉庫, 2025-10) not matched; rec0.line_items: matched 0/7, extra 0 |
| H1 | handwritten | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='北陽エナジー株式会社'; record count: pred=0 truth=1; record 0 (いずみ営業所, 2025-07) not matched; rec0.line_items: matched 0/6, extra 0 |
| H2 | handwritten | needs_review → None | ❌ | document missing from results.json; document_type: pred=None truth='water'; issuer: pred=None truth='あさひ市水道部'; record count: pred=0 truth=1; record 0 (あさひ第三工場, 2025-06) not matched; rec0.line_items: matched 0/4, extra 0 |
| H3 | handwritten | needs_review → None | ❌ | document missing from results.json; document_type: pred=None truth='waste'; issuer: pred=None truth='エコサイクル産業株式会社'; record count: pred=0 truth=1; record 0 (いずみ第二工場, None) not matched; rec0.line_items: matched 0/8, extra 0 |
| M1 | multipage_multisite | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='東和電力サービス株式会社'; record count: pred=0 truth=3; record 0 (本社ビル, 2025-10) not matched; rec0.line_items: matched 0/5, extra 0; record 1 (第一工場, 2025-10) not matched; rec1.line_items: matched 0/5, extra 0; record 2 (物流センター, 2025-10) not matched; rec2.line_items: matched 0/5, extra 0 |
| M2 | multipage_multisite | success → None | ❌ | document missing from results.json; document_type: pred=None truth='water'; issuer: pred=None truth='みずほ台市上下水道局'; record count: pred=0 truth=2; record 0 (南口店, 2025-08) not matched; rec0.line_items: matched 0/4, extra 0; record 1 (北口店, 2025-08) not matched; rec1.line_items: matched 0/4, extra 0 |
| M3 | multipage_multisite | success → None | ❌ | document missing from results.json; document_type: pred=None truth='waste'; issuer: pred=None truth='グリーンフロー環境サービス株式会社'; record count: pred=0 truth=3; record 0 (本社事務所, 2025-09) not matched; rec0.line_items: matched 0/4, extra 0; record 1 (東倉庫, 2025-09) not matched; rec1.line_items: matched 0/4, extra 0; record 2 (港南工場, 2025-09) not matched; rec2.line_items: matched 0/4, extra 0 |
| M4 | multipage_multisite | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='さくら電灯合同会社'; record count: pred=0 truth=3; record 0 (本社, 2025-02) not matched; rec0.line_items: matched 0/6, extra 0; record 1 (本社, 2025-02) not matched; rec1.line_items: matched 0/5, extra 0; record 2 (いずみ倉庫, 2025-02) not matched; rec2.line_items: matched 0/6, extra 0 |
| R1 | rotated_skewed_lowres | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='みなと新電力株式会社'; record count: pred=0 truth=1; record 0 (みなと物流倉庫, 2025-05) not matched; rec0.line_items: matched 0/6, extra 0 |
| R2 | rotated_skewed_lowres | success → None | ❌ | document missing from results.json; document_type: pred=None truth='waste'; issuer: pred=None truth='グリーンフロー環境サービス株式会社'; record count: pred=0 truth=1; record 0 (ひかり資材置場, 2025-04) not matched; rec0.line_items: matched 0/7, extra 0 |
| R3 | rotated_skewed_lowres | success → None | ❌ | document missing from results.json; document_type: pred=None truth='water'; issuer: pred=None truth='西海県いずみ広域水道企業団'; record count: pred=0 truth=1; record 0 (いずみ駅前店, 2025-12) not matched; rec0.line_items: matched 0/4, extra 0 |
| S1 | scan_only | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='さくら電灯合同会社'; record count: pred=0 truth=1; record 0 (ひかり加工センター, 2025-04) not matched; rec0.line_items: matched 0/5, extra 0 |
| S2 | scan_only | success → None | ❌ | document missing from results.json; document_type: pred=None truth='water'; issuer: pred=None truth='西海県いずみ広域水道企業団'; record count: pred=0 truth=1; record 0 (いずみ配送センター, 2025-05) not matched; rec0.line_items: matched 0/4, extra 0 |
| S3 | scan_only | success → None | ❌ | document missing from results.json; document_type: pred=None truth='waste'; issuer: pred=None truth='エコサイクル産業株式会社'; record count: pred=0 truth=1; record 0 (いずみ食品工場, 2025-03) not matched; rec0.line_items: matched 0/6, extra 0 |
| S4 | scan_only | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='みなと新電力株式会社'; record count: pred=0 truth=1; record 0 (あさひ研究棟, 2025-11) not matched; rec0.line_items: matched 0/6, extra 0 |
| S5 | scan_only | success → None | ❌ | document missing from results.json; document_type: pred=None truth='water'; issuer: pred=None truth='あさひ市水道部'; record count: pred=0 truth=1; record 0 (あさひ市民センター前店, 2025-02) not matched; rec0.line_items: matched 0/4, extra 0 |
| V1 | vector_standard | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='東和電力サービス株式会社'; record count: pred=0 truth=1; record 0 (港南工場, 2025-06) not matched; rec0.line_items: matched 0/6, extra 0 |
| V2 | vector_standard | success → None | ❌ | document missing from results.json; document_type: pred=None truth='water'; issuer: pred=None truth='みずほ台市上下水道局'; record count: pred=0 truth=1; record 0 (みずほ台営業所, 2025-07) not matched; rec0.line_items: matched 0/4, extra 0 |
| V3 | vector_standard | success → None | ❌ | document missing from results.json; document_type: pred=None truth='waste'; issuer: pred=None truth='株式会社クリーンリンク環境'; record count: pred=0 truth=1; record 0 (第二物流センター, 2025-07) not matched; rec0.line_items: matched 0/8, extra 0 |
| V4 | vector_standard | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='みなと新電力株式会社'; record count: pred=0 truth=1; record 0 (北部営業所, 2025-09) not matched; rec0.line_items: matched 0/6, extra 0 |
| V5 | vector_standard | success → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='北陽エナジー株式会社'; record count: pred=0 truth=1; record 0 (いずみ第一工場, 2025-10) not matched; rec0.line_items: matched 0/5, extra 0 |
| X1 | missing_required | needs_review → None | ❌ | document missing from results.json; document_type: pred=None truth='electricity'; issuer: pred=None truth='さくら電灯合同会社'; record count: pred=0 truth=1; record 0 (ひかり第二営業所, None) not matched; rec0.line_items: matched 0/6, extra 0 |
| X2 | missing_required | needs_review → None | ❌ | document missing from results.json; document_type: pred=None truth='water'; issuer: pred=None truth='みずほ台市上下水道局'; record count: pred=0 truth=1; record 0 (みずほ台倉庫, 2025-11) not matched; rec0.line_items: matched 0/4, extra 0 |
