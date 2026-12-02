# Spec: <name>

Status: draft
Version: 0.1

Every spec in this repo uses this template. Universal language
only: cloud and tool names belong in mappings, not in specs.

## Purpose
One or two sentences: what this does and why it exists.

## Inputs
What arrives: format, source, frequency, volume range, and the
fields it must carry.

## Outputs
What is produced: shape, fields, and who or what consumes it.

## Rules
The numbered behaviour, in order. Each rule uses terms from the
vocabulary (spec-driven-development/vocabulary.md). A term a spec
needs that the vocabulary lacks is added to the vocabulary first.

## Configuration
The choices an implementer sets for their case: names, values
they may take, and the default when there is one.

## Guarantees
What is always true when this runs correctly. Examples: running
twice gives the same result; no record is lost; duplicates are
removed by the stated key.

## Evals
How a correct implementation is confirmed. An eval is a check
an AI code assistant can run, and every eval has four parts:

- Name: what it proves, in a few words.
- Fixture: the small input it runs on.
- Action: what is run (this use case, or this pipeline stage).
- Expected result and pass rule: what must come out, stated as
  an exact match or with a tolerance.

A spec is not complete without evals for its main rules and
its guarantees. When an implementation bug escapes the evals,
a new eval is written for that bug, so it cannot pass silently
again.

## Open gaps
Parts known to map partially to some targets, or still undecided.
A gap written here is information, not a failure.
