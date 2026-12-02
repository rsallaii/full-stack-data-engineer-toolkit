# Spec: denormalization

Status: draft
Version: 0.1

## Purpose
Enrich a table with attributes from reference data, producing
one wide table readers can use without joins.

## Inputs
- A fact table (the events or transactions).
- One or more reference tables, each with a join key and the
  attributes to bring across.

## Outputs
One table: every fact row, plus the reference attributes for
its key.

## Rules
1. The join is a left join from the fact table: a fact row is
   never lost because reference data is missing.
2. A fact row with no matching reference row keeps its place,
   with the enriched attributes empty and a flag column marking
   it unmatched.
3. Reference data is read as of the run's date; when reference
   history matters, the pipeline states which version to use.

## Configuration
- Join keys and attribute lists, per pipeline.
- Name of the unmatched flag column: default `is_unmatched`.

## Guarantees
- Output row count equals fact row count, always.
- Enriched values for a key are identical on every row with
  that key in the same run.

## Evals
- Eval 1, no rows lost: fixture of 4 fact rows, reference data
  covering 3 of the keys. Expected: 4 rows out, 1 flagged
  unmatched with empty attributes.
- Eval 2, attributes carried: fixture where a key appears on 2
  fact rows. Expected: both rows carry the same enriched values.

## Open gaps
- Slowly changing reference data (an attribute that changes
  over time) needs a versioning rule per pipeline; v0.1 reads
  current values.
