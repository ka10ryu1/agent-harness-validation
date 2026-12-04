# Test 4 evaluation: test4-B-full

| metric | value |
|---|---|
| documents in run / in results.json | 30 / 30 |
| JSON Schema: whole file valid / per-document valid | True (0 errors) / 100.0% |
| document exact match (fields + line items + status) / excluding line items | 93.3% / 93.3% |
| status accuracy | 96.7% |
| field accuracy (micro, incl. correct nulls) | 99.4% |
| field precision / recall / F1 (micro) | 99.2% / 99.2% / 99.2% |
| usage value+unit pair accuracy | 92.9% |
| billed amount accuracy | 100.0% |
| line items: omission rate / extra rate / aggregate rows as items | 0.0% / 0.0% / 0 |
| totals found / aggregate rows as records | 7/7 / 0 |
| hallucination (non-null where not printed) | 0/97 (0.0%), spurious records 0 |
| evidence present / page correct / text contains value | 100.0% / 100.0% / 100.0% |
| out_of_scope precision / recall | 100.0% / 100.0% |
| needs_review precision / recall | 80.0% / 100.0% |
| silent errors (pred success but wrong) | 4.3% ['S3'] |
| false review (truth success, flagged) | 4.2% ['M3'] |
| human review reduction (auto-passed and correct) | 80.0% |
| review reason code matches | 100.0% |

## Fields

| field | accuracy | precision | recall | F1 | hallucinated |
|---|---:|---:|---:|---:|---:|
| site_name | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| customer_number | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| contract_number | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| billing_date | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| usage_start_date | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| usage_end_date | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| target_month | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| usage_amount | 93.0% | 92.9% | 92.9% | 92.9% | 0 |
| usage_unit | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| billed_amount | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| document_type | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| issuer | 100.0% | 100.0% | 100.0% | 100.0% | 0 |

## By category

| category | docs | doc exact | status | field accuracy |
|---|---:|---:|---:|---:|
| annual_summary | 3 | 100.0% | 100.0% | 100.0% |
| bimonthly | 2 | 100.0% | 100.0% | n/a |
| handwritten | 3 | 100.0% | 100.0% | 100.0% |
| missing_required | 2 | 100.0% | 100.0% | 100.0% |
| multi_dates | 3 | 100.0% | 100.0% | 100.0% |
| multipage_multisite | 4 | 75.0% | 75.0% | 97.3% |
| rotated_skewed_lowres | 3 | 100.0% | 100.0% | 100.0% |
| scan_only | 5 | 80.0% | 100.0% | 98.0% |
| vector_standard | 5 | 100.0% | 100.0% | 100.0% |

## Per document

| key | category | truth → pred status | exact | errors |
|---|---|---|---|---|
| A1 | annual_summary | success → success | ✅ |  |
| A2 | annual_summary | success → success | ✅ |  |
| A3 | annual_summary | success → success | ✅ |  |
| B1 | bimonthly | out_of_scope → out_of_scope | ✅ |  |
| B2 | bimonthly | out_of_scope → out_of_scope | ✅ |  |
| D1 | multi_dates | success → success | ✅ |  |
| D2 | multi_dates | success → success | ✅ |  |
| D3 | multi_dates | success → success | ✅ |  |
| H1 | handwritten | success → success | ✅ |  |
| H2 | handwritten | needs_review → needs_review | ✅ |  |
| H3 | handwritten | needs_review → needs_review | ✅ |  |
| M1 | multipage_multisite | success → success | ✅ |  |
| M2 | multipage_multisite | success → success | ✅ |  |
| M3 | multipage_multisite | success → needs_review | ❌ | rec0.usage_amount: pred=1742 truth=1741.6; rec1.usage_amount: pred=1627 truth=1627.1; rec2.usage_amount: pred=1384 truth=1383.9 |
| M4 | multipage_multisite | success → success | ✅ |  |
| R1 | rotated_skewed_lowres | success → success | ✅ |  |
| R2 | rotated_skewed_lowres | success → success | ✅ |  |
| R3 | rotated_skewed_lowres | success → success | ✅ |  |
| S1 | scan_only | success → success | ✅ |  |
| S2 | scan_only | success → success | ✅ |  |
| S3 | scan_only | success → success | ❌ | rec0.usage_amount: pred=2532 truth=2531.5 |
| S4 | scan_only | success → success | ✅ |  |
| S5 | scan_only | success → success | ✅ |  |
| V1 | vector_standard | success → success | ✅ |  |
| V2 | vector_standard | success → success | ✅ |  |
| V3 | vector_standard | success → success | ✅ |  |
| V4 | vector_standard | success → success | ✅ |  |
| V5 | vector_standard | success → success | ✅ |  |
| X1 | missing_required | needs_review → needs_review | ✅ |  |
| X2 | missing_required | needs_review → needs_review | ✅ |  |
