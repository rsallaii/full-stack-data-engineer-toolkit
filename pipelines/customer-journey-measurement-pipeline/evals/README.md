# Evals: customer journey measurement pipeline

Status: draft

The golden files for this pipeline's end to end evals, plus
the stage checks the implement-spec skill runs as it builds.

## Files

| File | What it is |
|---|---|
| `touchpoints.csv` | Fixture input: 9 rows (one deliberate duplicate, one email open, two window boundary cases) across email, organic web and in-app |
| `revenue_events.csv` | Fixture input: 6 purchases totalling 420 USD |
| `expected_journeys.csv` | The user journeys the fixture must produce: touchpoint ids in time order per purchase (empty for none) |
| `expected_attributed.csv` | The attributed rows the fixture must produce |
| `expected_totals.csv` | The campaign totals the fixture must produce; unattributed is its own campaign value |
| `run_evals.py` | Reference runner: executes the spec semantics on the fixtures and checks every eval below |

## Evals

| # | Eval | Stage it gates |
|---|---|---|
| 1 | Dedupe: the repeated touchpoint is counted once | Clean events |
| 2 | Eligibility: the email open is recorded but never eligible | Select eligible touchpoints |
| 3 | Journeys: rows match `expected_journeys.csv` exactly (one row per purchase, touchpoints in time order, empty when none) | Build user journeys |
| 4 | Attribution: rows match `expected_attributed.csv` exactly (last touch read from the journeys) | Attribute |
| 5 | Totals: rows match `expected_totals.csv` exactly | Campaign totals |
| 6 | Reconciliation: credited plus unattributed equals the fixture's total purchase revenue, 420 | Whole pipeline |
| 7 | Rerun safety: a second run produces identical outputs | Whole pipeline |
| 8 | Window boundary: a touchpoint exactly 3 days before its purchase is in the journey; one 3 days and an hour before is outside it | Build user journeys |

An implementation on a target system passes these evals when,
given the same fixtures, its attributed table and campaign
totals equal the expected files and its stage counts match
evals 1 and 2.
