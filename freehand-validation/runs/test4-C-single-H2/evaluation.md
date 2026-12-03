# Test 4 evaluation: test4-C-single-H2

| metric | value |
|---|---|
| documents in run / in results.json | 1 / 1 |
| JSON Schema: whole file valid / per-document valid | True (0 errors) / 100.0% |
| document exact match (fields + line items + status) / excluding line items | 100.0% / 100.0% |
| status accuracy | 100.0% |
| field accuracy (micro, incl. correct nulls) | 100.0% |
| field precision / recall / F1 (micro) | 100.0% / 100.0% / 100.0% |
| usage value+unit pair accuracy | 100.0% |
| billed amount accuracy | 100.0% |
| line items: omission rate / extra rate / aggregate rows as items | 0.0% / 0.0% / 0 |
| totals found / aggregate rows as records | 0/0 / 0 |
| hallucination (non-null where not printed) | 0/1 (0.0%), spurious records 0 |
| evidence present / page correct / text contains value | 100.0% / 100.0% / 100.0% |
| out_of_scope precision / recall | n/a / n/a |
| needs_review precision / recall | 100.0% / 100.0% |
| silent errors (pred success but wrong) | n/a [] |
| false review (truth success, flagged) | n/a [] |
| human review reduction (auto-passed and correct) | 0.0% |
| review reason code matches | 100.0% |

## Fields

| field | accuracy | precision | recall | F1 | hallucinated |
|---|---:|---:|---:|---:|---:|
| site_name | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| customer_number | 100.0% | 100.0% | 100.0% | 100.0% | 0 |
| contract_number | 100.0% | n/a | n/a | n/a | 0 |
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
| handwritten | 1 | 100.0% | 100.0% | 100.0% |

## Per document

| key | category | truth → pred status | exact | errors |
|---|---|---|---|---|
| H2 | handwritten | needs_review → needs_review | ✅ |  |
