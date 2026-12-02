# Skill: implement-spec

Status: draft
Version: 0.1

## Purpose
Implement a pipeline spec on a target system. The skill is the
procedure an AI code assistant follows. The procedure is the
same for every target; only the mapping differs.

## Inputs
- A pipeline spec (its stages name use case specs).
- A target system name (for example: AWS).

## Procedure
1. Read the pipeline spec end to end. List its stages and the
   use case spec each stage names.
2. Read each named use case spec, and the vocabulary. Collect
   every universal term the specs use.
3. Read the target system's mapping file. For each universal
   term, note its row.
4. Gap check: if any term has no mapping row, stop. Report the
   term, the spec that uses it, and what decision is needed.
   Never guess a service or a behaviour the mapping does not
   state.
5. Implement one stage at a time, in spec order. For each
   stage, state which mapping rows you used before writing it.
6. After each stage, run that stage's evals from the use case
   spec. If an eval fails, stop, report the eval and the actual
   result, and leave the stage marked unfinished. Do not
   proceed to the next stage on a failed eval.
7. When all stages pass, run the pipeline's end to end evals
   from its `evals/` folder. The implementation is confirmed
   only when they pass.
8. Report: the files produced, the eval results stage by
   stage, any gaps found, and the issues the run exposed, for
   the feedback loop.

## Feedback loop duties
Close every run by listing what should improve: unclear spec
wording, mapping rows that were wrong or missing, evals that
were too weak to catch a problem seen by eye. A bug that
escaped the evals becomes a proposed new eval, written in the
spec template's eval format.

## Rules for the implementer
- Specs and mappings are the only sources of truth. Production
  habits from other systems are not a source.
- Partial mappings are reported as partial, with the part that
  is covered and the part that is not.
- Nothing about the target system is invented: no service
  names, limits or behaviours beyond what the mapping states
  or the system's public documentation confirms.
