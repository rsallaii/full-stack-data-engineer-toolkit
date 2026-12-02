# Evals: email metrics pipeline

Status: draft

The golden files for this pipeline's end to end evals, plus the
stage eval checks the implement-spec skill runs as it builds.

## Files

| File | What it is |
|---|---|
| `raw_events.csv` | Fixture input: 12 events for two campaigns, including one repeated event |
| `campaigns.csv` | Fixture reference data for the denormalization stage |
| `expected_metrics.csv` | The metrics the fixture must produce, rates included |
| `run_evals.py` | Reference runner: executes the spec semantics on the fixtures and checks every eval below |

## Evals

| # | Eval | Stage it gates |
|---|---|---|
| 1 | Validation: every input is accounted for, clean plus rejected equals input | Clean events |
| 2 | Dedupe: the repeated event is counted once, 11 rows survive | Clean events |
| 3 | Denormalization: no rows lost, every row enriched | Denormalized table |
| 4 | End to end: produced metrics match `expected_metrics.csv` exactly | Metrics table |
| 5 | Rerun safety: a second run produces identical metrics | Whole pipeline |

An implementation on a target system passes these evals when,
given the same fixtures, its metrics table equals
`expected_metrics.csv` and its stage counts match evals 1 to 3.
