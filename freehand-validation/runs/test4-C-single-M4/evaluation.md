# Test 4 evaluation: test4-C-single-M4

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
| totals found / aggregate rows as records | 1/1 / 0 |
| hallucination (non-null where not printed) | 0/0 (n/a), spurious records 0 |
| evidence present / page correct / text contains value | 100.0% / 100.0% / 100.0% |
| out_of_scope precision / recall | n/a / n/a |
| needs_review precision / recall | n/a / n/a |
| silent errors (pred success but wrong) | 0.0% [] |
| false review (truth success, flagged) | 0.0% [] |
| human review reduction (auto-passed and correct) | 100.0% |
| review reason code matches | n/a |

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
| multipage_multisite | 1 | 100.0% | 100.0% | 100.0% |

## Per document

| key | category | truth → pred status | exact | errors |
|---|---|---|---|---|
| M4 | multipage_multisite | success → success | ✅ |  |
