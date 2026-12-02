# Spec: validation and cleansing

Status: draft
Version: 0.1

## Purpose
Check incoming records against stated rules. Records that pass
continue unchanged. Records that fail are set aside with the
rule they failed, never silently dropped and never silently
fixed.

## Inputs
A table of records, and a list of validation rules per column:
required fields, allowed values, value ranges, formats.

## Outputs
- A clean table: the records that passed every rule.
- A rejects table: the failed records, each with the rule it
  failed and the record as received.

## Rules
1. Rules are checked in the order listed; the first failed rule
   is the recorded reason.
2. Validation never edits a value. Trimming, recasing and other
   fixes are separate, explicit transforms when a pipeline asks
   for them.
3. The count of input records always equals clean records plus
   rejected records.

## Configuration
- The rule list, per pipeline.
- Whether a rule failure stops the run (for rules marked
  critical) or only sets the record aside.

## Guarantees
- Every record is accounted for: clean, or rejected with a
  named rule.
- The clean table contains only records that pass every rule.

## Evals
- Eval 1, accounting: fixture of 6 records, 2 failing different
  rules. Expected: 4 clean, 2 rejected, each reject naming its
  rule.
- Eval 2, critical rule: fixture with 1 record failing a
  critical rule. Expected: the run stops and reports the rule.

## Open gaps
- Rule language is stated in prose per pipeline for v0.1; a
  shared rule notation is future work.
