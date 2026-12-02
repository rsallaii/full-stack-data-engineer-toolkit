#!/usr/bin/env python3
"""Reference eval runner for the email metrics pipeline (spec v0.1).

System-agnostic: it executes the spec semantics directly on the
golden fixtures in this folder and checks each eval in the
pipeline spec and the use case specs it names. An implementation
on a target system passes the same evals when its outputs match
expected_metrics.csv for the same fixtures.
"""
import csv
from collections import OrderedDict
from pathlib import Path

HERE = Path(__file__).parent
ALLOWED_TYPES = {"sent", "open", "click", "bounce", "unsubscribe"}
results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


def load(name):
    with open(HERE / name, newline="") as f:
        return list(csv.DictReader(f))


def run_pipeline(events, campaigns):
    # Stage: validation (required fields, allowed event types)
    clean, rejects = [], []
    for e in events:
        if not all(e[k] for k in ("event_id", "event_type", "campaign_id", "recipient_id", "event_ts")):
            rejects.append((e, "required field empty"))
        elif e["event_type"] not in ALLOWED_TYPES:
            rejects.append((e, "event_type not allowed"))
        else:
            clean.append(e)
    # Stage: deduplication by event_id, keep first
    seen, deduped = set(), []
    for e in clean:
        if e["event_id"] not in seen:
            seen.add(e["event_id"])
            deduped.append(e)
    # Stage: denormalization (left join campaigns, flag unmatched)
    camp = {c["campaign_id"]: c for c in campaigns}
    denorm = []
    for e in deduped:
        row = dict(e)
        c = camp.get(e["campaign_id"])
        row["campaign_name"] = c["campaign_name"] if c else ""
        row["channel"] = c["channel"] if c else ""
        row["send_date"] = c["send_date"] if c else ""
        row["is_unmatched"] = "false" if c else "true"
        denorm.append(row)
    # Stage: aggregation per campaign per day
    groups = OrderedDict()
    for r in denorm:
        key = (r["campaign_id"], r["event_ts"][:10])
        groups.setdefault(key, []).append(r)

    def count(rows, t):
        return sum(1 for r in rows if r["event_type"] == t)

    def uniq(rows, t):
        return len({r["recipient_id"] for r in rows if r["event_type"] == t})

    metrics = []
    for (cid, day), rows in groups.items():
        sends = count(rows, "sent")
        uo, uc = uniq(rows, "open"), uniq(rows, "click")
        metrics.append(OrderedDict([
            ("campaign_id", cid), ("day", day),
            ("sends", sends), ("opens", count(rows, "open")),
            ("unique_opens", uo), ("clicks", count(rows, "click")),
            ("unique_clicks", uc), ("bounces", count(rows, "bounce")),
            ("unsubscribes", count(rows, "unsubscribe")),
            ("open_rate", f"{(uo / sends if sends else 0):.4f}"),
            ("click_rate", f"{(uc / sends if sends else 0):.4f}"),
        ]))
    return clean, rejects, deduped, denorm, metrics


def main():
    events = load("raw_events.csv")
    campaigns = load("campaigns.csv")
    clean, rejects, deduped, denorm, metrics = run_pipeline(events, campaigns)

    check("validation: every input accounted for",
          len(clean) + len(rejects) == len(events) and len(rejects) == 0,
          f"{len(clean)} clean, {len(rejects)} rejected of {len(events)}")
    check("dedupe: repeated event counted once",
          len(deduped) == 11 and len({e['event_id'] for e in deduped}) == 11,
          f"{len(deduped)} rows after dedupe")
    check("denormalization: no rows lost",
          len(denorm) == len(deduped) and all(r["is_unmatched"] == "false" for r in denorm),
          f"{len(denorm)} rows enriched")

    expected = load("expected_metrics.csv")
    got = [{k: str(v) for k, v in m.items()} for m in metrics]
    check("end to end: metrics match the golden file", got == expected,
          "exact match incl. rates" if got == expected else f"got {got}")

    _, _, _, _, metrics2 = run_pipeline(events, campaigns)
    check("rerun safety: second run identical", metrics2 == metrics)

    failed = [n for n, ok, _ in results if not ok]
    print()
    print("ALL EVALS PASS" if not failed else f"FAILED: {failed}")
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
