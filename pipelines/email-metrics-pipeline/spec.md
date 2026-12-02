# Spec: email metrics pipeline

Status: draft
Version: 0.1

## Purpose
Turn raw email events into a published metrics table: per
campaign per day, sends, opens, unique opens, clicks, unique
clicks, bounces, unsubscribes, open rate and click rate.

## Inputs
- Email events arriving as an event stream. Each event carries:
  event_id, event_type (sent, open, click, bounce, unsubscribe),
  campaign_id, recipient_id, event timestamp.
- Campaign reference data: campaign_id, campaign name, channel,
  send date. Updated when campaigns are created or changed.

## Outputs
- Raw table: one row per event, as received.
- Denormalized table: one row per clean event, enriched with
  campaign name, channel and send date.
- Metrics table: one row per campaign per day, published to
  reporting.

## Stages
Each stage names the use case that defines how it works.

1. Ingest events: data-ingestion / streaming-event-ingestion
2. Store raw events: infra-and-storage / raw-storage
3. Clean events: data-transform / validation-and-cleansing,
   then data-transform / deduplication (key: event_id, keep
   first received)
4. Build the denormalized table: data-transform /
   denormalization (join key: campaign_id)
5. Build the metrics table: data-transform / aggregation
   (group by campaign and day)
6. Set access on each table: permissions / table-access
7. Publish the metrics table: data-export /
   publish-to-reporting

## Configuration
- Metric definitions: open rate = unique opens / sends; click
  rate = unique clicks / sends; rates rounded to 4 decimals.
- Late event window: events arriving up to 3 days late are
  included by rerunning the affected days.
- Schedule: metrics rebuilt daily, plus reruns on demand.

## Guarantees
- Rerunning any day gives the same metrics for that day.
- No event is counted twice: deduplication by event_id runs
  before every aggregation.
- An invalid event is never silently dropped: it is set aside
  with its failure reason.

## Evals
End to end evals live in `evals/`, as golden files: sample raw
events in, expected metrics out.

- Eval 1, dedupe before counting: the fixture repeats one event.
  Expected: the repeated event is counted once.
- Eval 2, metrics per campaign: the fixture covers two campaigns
  with sends, opens, clicks and a bounce. Expected: the metrics
  rows match the expected file exactly, rates included.
- Eval 3, rerun safety: run the fixture twice. Expected: the
  metrics are identical both times.

## Open gaps
- Bounce and unsubscribe events for a campaign are counted on
  the day the event occurred, not the send day of the campaign.
  Acceptable for v0.1; revisiting needs a send level key the
  events do not yet carry.
