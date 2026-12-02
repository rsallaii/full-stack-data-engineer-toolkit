# Email metrics pipeline

Status: draft

## Setting

Email is a revenue channel, not a reporting chore. Campaigns
are planned against targets: this launch has to produce this
much demand, this newsletter has to keep this audience
engaged, and after every send the same question lands: did
it work, and what do we send next?

Today that question takes longer to answer than it should,
because it has three answers. The platform counts one way,
the dashboard another, an analyst's spreadsheet a third: one
counts every open, another counts people, a third quietly
drops the bounces. So the meeting about results becomes a
meeting about whose numbers are right, and the decision
waits.

This pipeline exists so that argument happens once, in
writing, in the metric definitions, and never again in a
meeting.

## The business question

Per campaign, what did our email actually do: how many were
sent, how many were opened, how many were clicked, and are
the numbers solid enough to decide what to send next?

Working backwards from that question gives the design. The
numbers must be per campaign per day, so events need a
campaign and a day. The rates must mean the same thing in
every report, so each metric gets one written definition.
And the numbers must be defensible when challenged, so no
event is counted twice and a rerun changes nothing.

## What this pipeline promises

Four promises, stated in business terms. The rest of this
document, and the spec and evals behind it, exist to keep
them.

- **One set of numbers.** Every report reads the same metrics
  table. If two reports disagree, one of them is not reading
  this pipeline, and that is findable.
- **Nothing counted twice, nothing silently lost.** Every
  event in is accounted for in the metrics, and the totals
  reconcile back to the raw events.
- **Numbers do not change silently.** A rerun of a day gives
  the same result. Late events change a day only when that
  day is deliberately rerun.
- **Definitions in writing.** Open rate means unique opens
  over sends, everywhere, and the definition lives with this
  pipeline, not in someone's spreadsheet.

## How email events are represented

One primitive: the **event**. Each event is one recorded
thing that happened to one message: event_id, event_type,
campaign_id, recipient_id, timestamp. The five event types
are sent, open, click, bounce and unsubscribe. Everything in
the metrics table is derived from counting these events, and
from counting distinct recipients behind them.

Two properties of the raw material shape the design:

- **Opens are unreliable.** Privacy features in mail clients
  prefetch messages, recording opens nobody made. Opens are
  still counted, because the trend is informative, but no
  decision in this pipeline rests on opens alone, and the
  headline rates are built from unique recipients, not raw
  opens.
- **Events repeat and arrive late.** Platforms redeliver
  events, so the same event_id can arrive twice; opens and
  clicks can arrive days after the send. Deduplication by
  event_id and reruns of affected days are therefore part of
  the design, not error handling.

One campaign shows the whole mechanics, from the eval
fixture. On Jan 5, campaign C1 (January Newsletter) sends to
three recipients. r1 opens twice and clicks once, r2 opens
once, r3 bounces:

| Metric | Value | Why |
|---|---|---|
| Sends | 3 | three sent events |
| Opens | 3 | r1 twice, r2 once |
| Unique opens | 2 | r1 and r2 |
| Clicks | 1 | r1 |
| Bounces | 1 | r3 |
| Open rate | 0.6667 | unique opens / sends |
| Click rate | 0.3333 | unique clicks / sends |

The gap between opens and unique opens, 3 versus 2, is the
repeat open by r1: counted in opens, counted once in unique
opens. That distinction is most of what this pipeline exists
to get right.

## The flow

```text
Raw events > raw table > denormalized table > metrics table > published
```

| Stage | What happens | Use case |
|---|---|---|
| Events arrive | Events land continuously and are stored as received | data-ingestion / streaming-event-ingestion |
| Raw table | One row per event, kept exactly as received | infra-and-storage / raw-storage |
| Clean events | Invalid events set aside with a reason; duplicates removed by event id | data-transform / validation-and-cleansing, deduplication |
| Denormalized table | Clean events enriched with campaign attributes | data-transform / denormalization |
| Metrics table | Events aggregated per campaign per day | data-transform / aggregation |
| Access | Each table readable by the teams that need it | permissions / table-access |
| Published | Metrics table available to reporting | data-export / publish-to-reporting |

## The tables

**Raw events**: event_id, event_type (sent, open, click, bounce,
unsubscribe), campaign_id, recipient_id, event timestamp.

**Denormalized events**: one row per clean event, plus the
campaign attributes readers always need: campaign name, channel,
send date.

**Metrics**, one row per campaign per day: sends, opens, unique
opens, clicks, unique clicks, bounces, unsubscribes, open rate
(unique opens / sends), click rate (unique clicks / sends). Rates
are rounded to 4 decimal places.

## Decisions worth naming

- Unique counts are per recipient: a recipient who opens three
  times counts once in unique opens, three times in opens.
- Rates use unique counts over sends, the definition most teams
  report externally. The other definition stays one configuration
  change away in the aggregation spec.
- Campaign attributes live in reference data, not in the
  events: name, channel and send date are joined on at the
  denormalized table, so a renamed campaign is renamed
  everywhere at once.
- Bounces and unsubscribes are counted on the day the event
  occurred, not the campaign's send day. Simpler and honest
  for v0.1; attributing them to the send day would need a
  send level key the events do not carry.
- A rerun of any day gives the same result: every stage is built
  to be rerun safely, so late events are handled by rerunning the
  affected days.
