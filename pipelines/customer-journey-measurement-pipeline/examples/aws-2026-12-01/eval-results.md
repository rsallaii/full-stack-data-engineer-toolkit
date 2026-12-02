# Eval results: skill run, 1 Dec 2026

Target: AWS mapping v0.1, spec v0.1
Method: reference runner (`evals/run_evals.py`) executing the
spec semantics on the golden fixtures. Native AWS execution
is recorded as a gap in the snapshot, so this stays
Status: draft.

| # | Eval | Result |
|---|---|---|
| 1 | Dedupe: repeated touchpoint counted once | PASS, 6 unique of 7 rows |
| 2 | Eligibility: email open never eligible | PASS, 5 eligible touchpoints |
| 3 | Journeys: rows match the golden file | PASS, exact match |
| 4 | Attribution: rows match the golden file | PASS, exact match |
| 5 | Totals: rows match the golden file | PASS, exact match |
| 6 | Reconciliation: credited plus unattributed equals 100% | PASS, 315 of 315 |
| 7 | Rerun safety: second run identical | PASS |

## Issues exposed, for the feedback loop

1. The window boundary (a touchpoint exactly 3 days before
   a purchase) is defined in the journey assembly (the
   pipeline README and Step 4 of the walkthrough) but not
   pinned by any fixture. Add a boundary case to the
   pipeline evals before a reviewed status is claimed.
2. Organic web touchpoints carry an empty campaign_id, which
   the totals stage would group as a blank campaign if an
   organic touchpoint ever won last touch. Resolved in the
   AWS snapshot on 2026-12-01: step 6 labels campaign-less
   credit `(organic web)`, so no published row has an empty
   campaign. No golden fixture case exercises it yet; the
   batch simulation does (organic web wins credit most days).
