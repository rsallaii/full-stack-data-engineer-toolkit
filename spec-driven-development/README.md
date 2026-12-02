# Spec driven development

Status: draft

The method behind the toolkit. Designs are written once, as specs
in a universal language. An AI code assistant implements a spec on
a target system by following a skill and a mapping. Evals confirm
the implementation does what the spec promises.

## The parts

| Part | Job |
|---|---|
| Vocabulary | Defines every universal term, once |
| Use case specs | One capability each, written with the spec template |
| Pipeline specs | End to end flows that name the use cases they use |
| Mappings | One file per target system: universal term, on this system, is this service |
| Skills | The procedure an AI code assistant follows to implement a spec |
| Evals | Runnable checks that confirm results before the work proceeds |

## How a spec is written

Every spec follows `templates/spec-template.md`: purpose, inputs,
outputs, rules, configuration, guarantees, evals, open gaps.
Specs use vocabulary terms only. A term a spec needs that the
vocabulary lacks is added to the vocabulary first. System and
tool names never appear in a spec; they belong in mappings.

## How a spec is implemented

The assistant follows the `implement-spec` skill:

1. Read the spec and the use case specs it names.
2. Read the target system's mapping.
3. Report any universal term the mapping does not cover, and stop
   on that gap. The mapping is decided by the engineer, never
   guessed by the assistant.
4. Implement one stage at a time.
5. After each stage, run that stage's evals. Proceed only when
   they pass.
6. Run the pipeline's end to end evals. The implementation is
   confirmed only when they pass.

## Evals

An eval is a check an assistant can run: a name, a fixture input,
an action, and the expected result with its pass rule. Stage
evals gate progress inside an implementation. End to end evals
confirm a finished pipeline against golden files: sample inputs
with the expected outputs, stored in the pipeline's `evals/`
folder.

## Maturity

Every spec and mapping carries a status: draft, reviewed, or
production verified. Production verified is earned by passing
evals on that system, with the results recorded in the pipeline's
`examples/` snapshot. It is never claimed without them.

## The feedback loop

After each implementation, the issues it exposed are written
down and the instructions are improved: the spec wording, the
mapping rows, the skill itself. A bug that escapes the evals
becomes a new eval. Each implementation makes the next one
faster and better.
