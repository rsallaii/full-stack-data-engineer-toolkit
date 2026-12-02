# Eval results: skill run, 1 Dec 2026

Target: AWS mapping v0.1, spec v0.1
Method: reference runner (`evals/run_evals.py`) executing the
spec semantics on the golden fixtures. Native AWS execution
is recorded as a gap in the snapshot, so this stays
Status: draft.

| # | Eval | Result |
|---|---|---|
| 1 | Dedupe: repeated touchpoint counted once | PASS, 8 unique of 9 rows |
| 2 | Eligibility: email open never eligible | PASS, 7 eligible touchpoints |
| 3 | Journeys: rows match the golden file | PASS, exact match |
| 4 | Window boundary: exactly 3 days in, 3 days plus an hour out | PASS |
| 5 | Attribution: rows match the golden file | PASS, exact match |
| 6 | Totals: rows match the golden file | PASS, exact match |
| 7 | Reconciliation: credited plus unattributed equals 100% | PASS, 420 of 420 |
| 8 | Rerun safety: second run identical | PASS |

Updated 2 Dec 2026: evals 1, 2 and 7 reflect the enlarged
fixture, and eval 4 is new (see issue 1, resolved).

## Issues exposed, for the feedback loop

1. RESOLVED 2 Dec 2026. The window boundary (a touchpoint
   exactly 3 days before a purchase) was defined in the
   journey assembly but not pinned by any fixture. The
   fixture now carries both sides of the boundary: t7 sits
   exactly 3 days before purchase x5 and is credited, and
   t8 sits 3 days and an hour before purchase x6, which is
   unattributed. Eval 4 pins the behaviour.
2. Organic web touchpoints carry an empty campaign_id, which
   the totals stage would group as a blank campaign if an
   organic touchpoint ever won last touch. Resolved in the
   AWS snapshot on 2026-12-01: step 6 labels campaign-less
   credit `(organic web)`, so no published row has an empty
   campaign. No golden fixture case exercises it yet; the
   batch simulation does (organic web wins credit most days).
