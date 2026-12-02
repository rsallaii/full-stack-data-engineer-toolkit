# Eval results: skill run, 9 Nov 2026

Target: AWS mapping v0.1, spec v0.1
Method: reference runner (`evals/run_evals.py`) executing the
spec semantics on the golden fixtures. Native AWS execution is
recorded as a gap in the AWS mapping, so this snapshot stays
Status: draft.

| # | Eval | Result |
|---|---|---|
| 1 | Validation: every input accounted for | PASS, 12 clean, 0 rejected of 12 |
| 2 | Dedupe: repeated event counted once | PASS, 11 rows after dedupe |
| 3 | Denormalization: no rows lost | PASS, 11 rows enriched, 0 unmatched |
| 4 | End to end: metrics match the golden file | PASS, exact match including rates |
| 5 | Rerun safety: second run identical | PASS |

## Issues exposed, for the feedback loop

1. The aggregation use case defines rate 0 for a zero
   denominator, but the natural SQL (NULLIF) produces NULL. The
   snapshot records the COALESCE correction. The aggregation
   spec already carries an eval for this (eval 2); the AWS
   mapping should gain a note when the native run happens.
2. The pipeline spec's open gap stands: bounces and
   unsubscribes are counted on event day, not send day. Needs a
   send level key in the events before it can be fixed.
