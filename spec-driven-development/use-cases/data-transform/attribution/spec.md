# Spec: attribution

Status: draft
Version: 0.1

## Purpose
Assign each revenue event's amount to the touchpoints that
preceded it for the same person, under a stated model, or to
the unattributed bucket when the journey has none. This is
the mechanic the customer journey measurement pipeline is
built on.

## Inputs
- User journeys: one row per revenue event (transaction_id,
  identity key, amount, currency, event timestamp) carrying
  that event's eligible touchpoints in time order, each with
  touchpoint_id, channel and campaign_id. An event with no
  eligible touchpoint carries an empty list.
- Assembling the journey is the calling pipeline's work, not
  this use case's: matching on the identity key, applying the
  lookback window, and deciding which interaction types count
  as a touchpoint (for example, an email click counts, an
  email open does not) all happen before this use case runs.
  This use case never joins.

## Outputs
One row per revenue event per credited touchpoint:
transaction_id, touchpoint_id, campaign_id, credited amount,
the model that produced it, the day. A revenue event with no
eligible touchpoint produces one row with the touchpoint
empty, the full amount, and the campaign empty: the
unattributed row.

## Rules
1. The journey is the unit of work. Its touchpoint list is
   already the eligible set for that revenue event, in time
   order, so the models below read positions in the list:
   last touch is the final element, first touch the first.
2. The model decides the shares. Last touch: the most recent
   touchpoint earns the full amount. First touch: the
   earliest earns the full amount. Equal split: the amount
   is shared equally across all touchpoints in the list.
3. Credit is conserved: the credited amounts for one
   transaction always sum to that transaction's amount. Under
   equal split, amounts are rounded to the currency's minor
   unit and any rounding remainder goes to the most recent
   touchpoint, so the sum holds exactly.
4. Every output row names the model that produced it. Rows
   from different models are never mixed in one output.
5. Refunds and cancellations are not inputs. This use case
   never sees them; what a pipeline does about refunds is the
   pipeline's stated decision, not this use case's behaviour.

## Configuration
- Model: last touch (default), first touch, or equal split.
- Scope: rule based models only. Data driven models are
  excluded by decision; they would need a training step and
  a training data contract that this use case does not
  define.
- The lookback window is not configuration here: it is
  applied by the pipeline when it assembles the journeys
  (the customer journey measurement pipeline uses 3 days).

## Guarantees
- Every revenue event produces at least one output row:
  credited, or unattributed at the full amount. No revenue
  disappears and none is counted twice.
- Same inputs and same configuration always give the same
  output, so a rerun replaces the previous output for the
  affected days without changing it.

## Evals
- Eval 1, last touch: one journey of 120 with three
  touchpoints, at 8, 5 and 1 days before the purchase.
  Expected: one row, 120 to the last touchpoint in the list,
  naming last touch.
- Eval 2, empty journey: one journey of 120 with an empty
  touchpoint list. Expected: one unattributed row at the
  full amount.
- Eval 3, equal split: the eval 1 journey under equal split.
  Expected: three rows of 40 each, summing to 120, naming
  equal split.
- Eval 4, first touch: the eval 1 journey under first touch.
  Expected: one row, 120 to the first touchpoint in the
  list, naming first touch.
- Eval 5, rerun: run eval 1 twice. Expected: identical
  output both times.
