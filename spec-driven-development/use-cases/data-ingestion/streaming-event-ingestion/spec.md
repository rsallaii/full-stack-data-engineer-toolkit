# Spec: streaming event ingestion

Status: draft
Version: 0.1

## Purpose
Land events from an event stream into raw storage, continuously
and in arrival order, exactly as received.

## Inputs
An event stream whose events carry the fields the consuming
pipeline declares. Arrival is continuous; volume varies by hour.

## Outputs
Events written to raw storage in arrival order, grouped into
small batches by time window, with the receive timestamp kept
alongside each event.

## Rules
1. Every event received is written. Ingestion never filters,
   corrects or enriches.
2. An event that cannot be parsed is written to a side output
   with the parse failure, never dropped silently.
3. Batching groups events by a configured time window; batch
   boundaries never split an event.

## Configuration
- Batch window: default 5 minutes.
- Side output name for unparsable events.

## Guarantees
- No received event is lost between the stream and raw storage.
- Arrival order is preserved within the stream's own ordering
  key.

## Evals
- Eval 1, nothing lost: fixture of 100 events on the stream.
  Expected: 100 events in raw storage, order preserved.
- Eval 2, unparsable event: fixture with 1 malformed event among
  9 valid ones. Expected: 9 events in raw storage, 1 in the side
  output with a parse failure note.

## Open gaps
- Exactly-once delivery depends on the target system; several
  systems offer at-least-once, which the deduplication use case
  downstream is designed to absorb.
