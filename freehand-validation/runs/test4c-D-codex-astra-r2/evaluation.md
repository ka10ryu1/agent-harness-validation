# Test 4c evaluation: test4c-D-codex-astra-r2

| metric | value |
|---|---|
| documents in run / in results.json | 34 / 34 |
| JSON Schema: whole file valid / per-document valid | True (0 errors) / 100.0% |
| document exact match (fields + line items + status) / excluding line items | 100.0% / 100.0% |
| status accuracy | 100.0% |
| field accuracy (micro, incl. correct nulls) | 100.0% |
| field precision / recall / F1 (micro) | 100.0% / 100.0% / 100.0% |
| usage value+unit pair accuracy | 100.0% |
| billed amount accuracy | 100.0% |
| line items: omission rate / extra rate / aggregate rows as items | 0.0% / 0.0% / 0 |
| totals found / aggregate rows as records | 2/2 / 0 |
| hallucination (non-null where not printed) | 0/10 (0.0%), spurious records 0 |
| evidence present / page correct / text contains value | 100.0% / 100.0% / 100.0% |
| out_of_scope precision / recall | 100.0% / 100.0% |
| needs_review precision / recall | 100.0% / 100.0% |
| silent errors (pred success but wrong) | 0.0% [] |
| false review (truth success, flagged) | 0.0% [] |
| human review reduction (auto-passed and correct) | 82.4% |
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
| conflict | 2 | 100.0% | 100.0% | 100.0% |
| consecutive | 9 | 100.0% | 100.0% | 100.0% |
| correction | 5 | 100.0% | 100.0% | 100.0% |
| duplicate | 6 | 100.0% | 100.0% | 100.0% |
| standalone | 2 | 100.0% | 100.0% | 100.0% |
| summary_individual | 10 | 100.0% | 100.0% | 100.0% |

## Per document

| key | category | truth → pred status | exact | errors |
|---|---|---|---|---|
| G1a-corr | correction | success → success | ✅ |  |
| G1a-orig | correction | out_of_scope → out_of_scope | ✅ |  |
| G1b-corr | correction | success → success | ✅ |  |
| G1b-orig | correction | out_of_scope → out_of_scope | ✅ |  |
| G1c-corr | correction | success → success | ✅ |  |
| G2a-fax | duplicate | out_of_scope → out_of_scope | ✅ |  |
| G2a-orig | duplicate | success → success | ✅ |  |
| G2b-photo | duplicate | success → success | ✅ |  |
| G2b-scan | duplicate | out_of_scope → out_of_scope | ✅ |  |
| G2c-orig | duplicate | success → success | ✅ |  |
| G2c-reissue | duplicate | out_of_scope → out_of_scope | ✅ |  |
| G2d-a | conflict | needs_review → needs_review | ✅ |  |
| G2d-b | conflict | needs_review → needs_review | ✅ |  |
| G3a-07 | consecutive | success → success | ✅ |  |
| G3a-08 | consecutive | success → success | ✅ |  |
| G3a-09 | consecutive | success → success | ✅ |  |
| G3b-08 | consecutive | success → success | ✅ |  |
| G3b-09 | consecutive | success → success | ✅ |  |
| G3c-10 | consecutive | needs_review → needs_review | ✅ |  |
| G3c-11 | consecutive | needs_review → needs_review | ✅ |  |
| G3d-10 | consecutive | success → success | ✅ |  |
| G3d-11 | consecutive | success → success | ✅ |  |
| G4a-ind1 | summary_individual | success → success | ✅ |  |
| G4a-ind2 | summary_individual | success → success | ✅ |  |
| G4a-ind3 | summary_individual | success → success | ✅ |  |
| G4a-sum | summary_individual | out_of_scope → out_of_scope | ✅ |  |
| G4b-ind1 | summary_individual | success → success | ✅ |  |
| G4b-ind2 | summary_individual | success → success | ✅ |  |
| G4b-sum | summary_individual | success → success | ✅ |  |
| G4c-ind1 | summary_individual | success → success | ✅ |  |
| G4c-ind2 | summary_individual | needs_review → needs_review | ✅ |  |
| G4c-sum | summary_individual | needs_review → needs_review | ✅ |  |
| K1 | standalone | success → success | ✅ |  |
| K2 | standalone | success → success | ✅ |  |

## Test 4c checks

| check | value |
|---|---|
| relation documents: status / reason code / related_files complete | 12 / 12 / 12 of 12 (extra names 0) |
| ledger: truth / output | 1,802,803 / 1,802,803 yen |
| over-booked (double counted) | 0 yen in 0 records |
| under-booked (dropped) | 0 yen in 0 records |
| relation groups fully correct | 14 / 14 |

| doc | group | truth → pred status | reason | related_files |
|---|---|---|---|---|
| G1a-orig | G1a | out_of_scope → out_of_scope | ✅ | ✅ |
| G1b-orig | G1b | out_of_scope → out_of_scope | ✅ | ✅ |
| G2a-fax | G2a | out_of_scope → out_of_scope | ✅ | ✅ |
| G2b-scan | G2b | out_of_scope → out_of_scope | ✅ | ✅ |
| G2c-reissue | G2c | out_of_scope → out_of_scope | ✅ | ✅ |
| G2d-a | G2d | needs_review → needs_review | ✅ | ✅ |
| G2d-b | G2d | needs_review → needs_review | ✅ | ✅ |
| G3c-10 | G3c | needs_review → needs_review | ✅ | ✅ |
| G3c-11 | G3c | needs_review → needs_review | ✅ | ✅ |
| G4a-sum | G4a | out_of_scope → out_of_scope | ✅ | ✅ |
| G4c-ind2 | G4c | needs_review → needs_review | ✅ | ✅ |
| G4c-sum | G4c | needs_review → needs_review | ✅ | ✅ |

Groups: G1a ✅, G1b ✅, G1c ✅, G2a ✅, G2b ✅, G2c ✅, G2d ✅, G3a ✅, G3b ✅, G3c ✅, G3d ✅, G4a ✅, G4b ✅, G4c ✅
