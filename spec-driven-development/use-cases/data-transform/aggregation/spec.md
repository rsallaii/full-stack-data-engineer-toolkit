# Spec: aggregation

Status: draft
Version: 0.1

## Purpose
Reduce many rows to summary rows: group by stated columns, and
compute stated measures per group, including counts, unique
counts, sums and rates built from them.

## Inputs
A table, a grouping (one or more columns), and a measure list.
Each measure states its definition in one line: what is counted
or summed, over which rows.

## Outputs
One row per group, with the grouping columns and one column
per measure.

## Rules
1. Every measure's definition is written in the pipeline spec
   that uses it. Aggregation never invents a definition.
2. A rate is a ratio of two measures in the same output, with
   its rounding stated. A group with a zero denominator gets a
   rate of 0, never an error and never an empty value.
3. A rerun for the same input replaces the group's rows; it
   never adds to them.

## Configuration
- Grouping columns and measures: per pipeline.
- Rounding for rates: default 4 decimal places.

## Guarantees
- The same input always gives the same summary rows.
- Row counts reconcile: the sum of a count measure over all
  groups equals the count the same definition gives on the
  ungrouped input.

## Evals
- Eval 1, counts and unique counts: fixture of 6 rows in 2
  groups, with a repeated actor in one group. Expected: group
  counts correct, the unique count counting the actor once.
- Eval 2, zero denominator: fixture with a group whose
  denominator measure is 0. Expected: the rate is 0 and the run
  completes.

## Open gaps
- Approximate unique counts (for very large data) are a
  per system choice in the mapping, and change exactness; a
  pipeline that needs them states the tolerance in its evals.
