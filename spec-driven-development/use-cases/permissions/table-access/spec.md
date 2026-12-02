# Spec: table access

Status: draft
Version: 0.1

## Purpose
Give each table the access rules its pipeline declares: which
teams, roles and service identities may read it, which may
write it, and nothing beyond that.

## Inputs
A table, and its declared access rules: reader list, writer
list, and any sensitivity note (for example, a table carrying
recipient level data).

## Outputs
Access rules applied on the target system for that table, and
a short record of what was granted, to whom, and why.

## Rules
1. Default is no access. A table is reachable only by the
   identities its rules name.
2. Jobs write through their service identity; people read
   through their team role. Shared personal credentials are
   never a writer.
3. A table marked sensitive grants reads to named roles only,
   and every grant is recorded.

## Configuration
- Reader and writer lists: per pipeline, per table.
- Sensitivity flag: per table.

## Guarantees
- An identity not named in the rules cannot read the table.
- Every grant on a table can be listed, with its reason.

## Evals
- Eval 1, default closed: create a table with rules naming one
  reader role. Expected: that role reads it; a second role is
  refused.
- Eval 2, record of grants: after applying rules, list the
  grants. Expected: exactly the declared readers and writers,
  each with its reason.

## Open gaps
- Row and column level rules are their own use case
  (row-and-column-access), written when a pipeline first needs
  them.
