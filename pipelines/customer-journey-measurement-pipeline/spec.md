# Spec: customer journey measurement pipeline

Status: draft
Version: 0.1

## Purpose
Credit each purchase to the touchpoints that preceded it,
under the last touch model, and publish per campaign per day
totals that reconcile to total purchase revenue: credited
plus unattributed equals 100%.

## Inputs
- Revenue events arriving as an event stream. Each carries:
  transaction_id, identity key, amount, currency, event
  timestamp.
- Touchpoint events arriving as an event stream. Each carries:
  touchpoint_id, identity key, channel, campaign_id,
  interaction type, event timestamp. Channels in v0.1: email,
  organic web, in-app.

## Outputs
- Raw tables: revenue events and touchpoints, as received.
- User journeys: one row per revenue event, carrying its
  eligible preceding touchpoints in time order.
- Attributed revenue: one row per revenue event per credited
  touchpoint, or one unattributed row at the full amount.
- Campaign totals: one row per campaign per day per currency,
  published to reporting, with unattributed as its own row.

## Stages
Each stage names the use case that defines how it works.

1. Ingest both streams: data-ingestion /
   streaming-event-ingestion
2. Store raw events: infra-and-storage / raw-storage
3. Clean events: data-transform / validation-and-cleansing,
   then data-transform / deduplication (keys: transaction_id,
   touchpoint_id, keep first received)
4. Select eligible touchpoints: keep, per channel, the
   interactions that count. Email: click only. Organic web:
   session only, and only sessions arriving from organic
   search (a session arriving from a campaign link belongs to
   that channel and arrives as that channel's touchpoint).
   In-app: interaction only.
5. Build user journeys: data-transform / denormalization
   (one row per revenue event: the outcome plus its eligible
   touchpoints inside the window, in time order, as a list;
   an outcome with none gets an empty list)
6. Attribute: data-transform / attribution, reading the user
   journeys table only
7. Build campaign totals: data-transform / aggregation
   (group by campaign, day and currency; unattributed grouped
   as its own campaign value)
8. Set access on each table: permissions / table-access
9. Publish the campaign totals: data-export /
   publish-to-reporting

## Configuration
- Model: last touch. First touch and equal split exist in the
  attribution use case and are out of scope for this pipeline.
- Lookback window: 3 days.
- Identity matching: deterministic, on the shared identity
  key only. Probabilistic matching is excluded by decision,
  not deferred; revenue with no matching key is unattributed.
- Schedule: rebuilt daily, plus reruns on demand for late
  events.
- Refunds and cancellations are excluded: they are not an
  input to this pipeline. See the README's Money rules.

## Guarantees
- Credited plus unattributed equals total purchase revenue,
  per day and in total.
- No purchase is credited twice and none disappears.
- Rerunning any day gives the same totals for that day.

## Evals
End to end evals live in `evals/`, as golden files: sample
touchpoints and revenue events in, expected attributed rows
and expected campaign totals out.

- Eval 1, eligibility: the fixture includes an email open.
  Expected: the open is recorded but never credited.
- Eval 2, journeys: each purchase's journey lists its
  eligible touchpoints in time order; purchases with none
  get an empty list. Expected: rows match the golden file.
- Eval 3, last touch wins: one journey with email, organic
  web and in-app touchpoints. Expected: the full amount to
  the in-app touchpoint, the most recent.
- Eval 4, unattributed: one purchase with no touchpoints, and
  one whose only touchpoint is outside the window. Expected:
  both fully unattributed.
- Eval 5, totals reconcile: credited plus unattributed in the
  totals equals the fixture's total purchase revenue, 420.
- Eval 6, window boundary: one touchpoint exactly 3 days
  before its purchase, and one 3 days and an hour before.
  Expected: the first is in the journey and credited, the
  second is outside the window and its purchase is
  unattributed.
