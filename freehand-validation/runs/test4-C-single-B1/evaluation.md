# Test 4 evaluation: test4-C-single-B1

| metric | value |
|---|---|
| documents in run / in results.json | 1 / 1 |
| JSON Schema: whole file valid / per-document valid | True (0 errors) / 100.0% |
| document exact match (fields + line items + status) / excluding line items | 100.0% / 100.0% |
| status accuracy | 100.0% |
| field accuracy (micro, incl. correct nulls) | n/a |
| field precision / recall / F1 (micro) | n/a / n/a / n/a |
| usage value+unit pair accuracy | n/a |
| billed amount accuracy | n/a |
| line items: omission rate / extra rate / aggregate rows as items | n/a / n/a / 0 |
| totals found / aggregate rows as records | 0/0 / 0 |
| hallucination (non-null where not printed) | 0/0 (n/a), spurious records 0 |
| evidence present / page correct / text contains value | n/a / n/a / n/a |
| out_of_scope precision / recall | 100.0% / 100.0% |
| needs_review precision / recall | n/a / n/a |
| silent errors (pred success but wrong) | n/a [] |
| false review (truth success, flagged) | n/a [] |
| human review reduction (auto-passed and correct) | 100.0% |
| review reason code matches | 100.0% |

## Fields

| field | accuracy | precision | recall | F1 | hallucinated |
|---|---:|---:|---:|---:|---:|
| site_name | n/a | n/a | n/a | n/a | 0 |
| customer_number | n/a | n/a | n/a | n/a | 0 |
| contract_number | n/a | n/a | n/a | n/a | 0 |
| billing_date | n/a | n/a | n/a | n/a | 0 |
| usage_start_date | n/a | n/a | n/a | n/a | 0 |
| usage_end_date | n/a | n/a | n/a | n/a | 0 |
| target_month | n/a | n/a | n/a | n/a | 0 |
| usage_amount | n/a | n/a | n/a | n/a | 0 |
| usage_unit | n/a | n/a | n/a | n/a | 0 |
| billed_amount | n/a | n/a | n/a | n/a | 0 |
| document_type | n/a | n/a | n/a | n/a | 0 |
| issuer | n/a | n/a | n/a | n/a | 0 |

## By category

| category | docs | doc exact | status | field accuracy |
|---|---:|---:|---:|---:|
| bimonthly | 1 | 100.0% | 100.0% | n/a |

## Per document

| key | category | truth → pred status | exact | errors |
|---|---|---|---|---|
| B1 | bimonthly | out_of_scope → out_of_scope | ✅ |  |
