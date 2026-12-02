# Spec: deduplication

Status: draft
Version: 0.1

## Purpose
Remove repeated records from a table so each real world item
appears once, by a stated key and a stated rule for which copy
to keep.

## Inputs
A table that may contain repeated records, a dedupe key (one or
more columns), and a keep rule.

## Outputs
A table with one record per key value.

## Rules
1. Records sharing the key value are duplicates of each other.
2. The keep rule decides the survivor: keep first received,
   keep last received, or keep the record with the most fields
   filled.
3. Deduplication runs before any counting or aggregation that
   assumes one record per item.

## Configuration
- Dedupe key: set per pipeline (the email metrics pipeline
  uses event_id).
- Keep rule: default keep first received.

## Guarantees
- The output has exactly one record per key value.
- Rerunning on the output changes nothing.

## Evals
- Eval 1, duplicates removed: fixture of 5 rows, 2 sharing a
  key, keep first. Expected: 4 rows, the first copy surviving.
- Eval 2, idempotent: run the eval 1 output through again.
  Expected: the same 4 rows, unchanged.

## Open gaps
- Records that are near duplicates (same item, different key)
  are a matching problem, not deduplication; out of scope here.
