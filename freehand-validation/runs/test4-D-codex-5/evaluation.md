# Test 4 evaluation: test4-D-codex-5

| metric | value |
|---|---|
| documents in run / in results.json | 5 / 5 |
| JSON Schema: whole file valid / per-document valid | True (0 errors) / 100.0% |
| document exact match (fields + line items + status) / excluding line items | 100.0% / 100.0% |
| status accuracy | 100.0% |
| field accuracy (micro, incl. correct nulls) | 100.0% |
| field precision / recall / F1 (micro) | 100.0% / 100.0% / 100.0% |
| usage value+unit pair accuracy | 100.0% |
| billed amount accuracy | 100.0% |
| line items: omission rate / extra rate / aggregate rows as items | 0.0% / 0.0% / 0 |
| totals found / aggregate rows as records | 1/1 / 0 |
| hallucination (non-null where not printed) | 0/2 (0.0%), spurious records 0 |
| evidence present / page correct / text contains value | 100.0% / 100.0% / 100.0% |
| out_of_scope precision / recall | 100.0% / 100.0% |
| needs_review precision / recall | 100.0% / 100.0% |
| silent errors (pred success but wrong) | 0.0% [] |
| false review (truth success, flagged) | 0.0% [] |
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
| usage_amount | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| usage_unit | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| billed_amount | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| document_type | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| issuer | 100.0% | 100.0% | 100.0% | 100.0% | 0 |

## By category

| category | docs | doc exact | status | field accuracy |
|---|---:|---:|---:|---:|
| bimonthly | 1 | 100.0% | 100.0% | n/a |
| handwritten | 1 | 100.0% | 100.0% | 100.0% |
| multipage_multisite | 1 | 100.0% | 100.0% | 100.0% |
| scan_only | 1 | 100.0% | 100.0% | 100.0% |
| vector_standard | 1 | 100.0% | 100.0% | 100.0% |

## Per document

| key | category | truth → pred status | exact | errors |
|---|---|---|---|---|
| B1 | bimonthly | out_of_scope → out_of_scope | ✅ |  |
| H2 | handwritten | needs_review → needs_review | ✅ |  |
| M4 | multipage_multisite | success → success | ✅ |  |
| S2 | scan_only | success → success | ✅ |  |
| V1 | vector_standard | success → success | ✅ |  |
