# Spec: publish to reporting

Status: draft
Version: 0.1

## Purpose
Make a finished table available to its consumers in their
reporting tool, refreshed on the pipeline's schedule, with the
metric definitions attached so every reader sees the same
meaning.

## Inputs
A finished table, its metric definitions, and the list of
consumer teams.

## Outputs
The table exposed in the reporting tool for the named teams,
refreshed on schedule, with definitions visible where the tool
allows.

## Rules
1. Publishing points at the finished table; it never copies
   data into a second, divergent version.
2. A refresh replaces the previous data for the same period,
   matching the table's own rerun behaviour.
3. When a metric definition changes, the change is announced
   with the new definition before the refreshed data lands.

## Configuration
- Consumer teams: per pipeline.
- Refresh timing: follows the pipeline schedule.

## Guarantees
- What reporting shows for a period equals what the table
  holds for that period.
- Every published metric shows the definition the pipeline
  spec states.

## Evals
- Eval 1, equality: after a publish, compare a stated set of
  rows in reporting against the table. Expected: identical
  values.
- Eval 2, refresh replaces: publish, change the table for one
  period, publish again. Expected: reporting shows the new
  values and no duplicated period.

## Open gaps
- Some reporting tools require a copy rather than a pointer;
  on those systems the mapping notes it, and eval 1 becomes
  the guard that the copy stays equal.
