# Spec: raw storage

Status: draft
Version: 0.1

## Purpose
Keep data exactly as it arrived, queryable as a raw table,
partitioned by arrival date, for as long as the retention rule
states.

## Inputs
Batches of data as received from ingestion, with receive
timestamps.

## Outputs
A raw table: one row per record as received, partitioned by
arrival date. Content is never updated or corrected in place.

## Rules
1. Raw data is append-only. A correction arrives as new data
   downstream, never as an edit here.
2. Partitions are by arrival date, so any day can be re-read or
   rebuilt on its own.
3. Retention removes whole partitions past the retention age,
   and nothing younger.

## Configuration
- Retention: default 400 days.
- Partition column: arrival date.

## Guarantees
- Re-reading a partition returns exactly what arrived in it.
- Any later table can be rebuilt from raw storage alone.

## Evals
- Eval 1, fidelity: fixture of 10 records written, then read
  back. Expected: identical records, identical order within the
  partition.
- Eval 2, retention: fixture with partitions aged 399 and 401
  days at the default retention. Expected: the 399 day partition
  present, the 401 day partition removed.

## Open gaps
- None for v0.1.
