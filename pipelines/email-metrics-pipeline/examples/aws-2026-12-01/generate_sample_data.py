#!/usr/bin/env python3
"""Sample data generator for the email metrics pipeline's AWS
worked example.

Simulates how email platform data actually arrives: one batch
per day. Each day folder holds the events that ARRIVED that
day, plus a campaigns.csv at the root describing every
campaign sent during the run.

Each day, two campaigns send to a slice of the recipient
list. For each recipient a send produces a sent event, then
the realistic cascade: a few bounce, many open (some more
than once, which is what makes unique opens differ from
opens), some click, a few unsubscribe. The generator also
includes the mess of real feeds:

- duplicate rows (an event delivered twice)
- late events (an open timestamped yesterday, arriving today)

Usage:
  python3 generate_sample_data.py --days 14 --recipients 300 \
      --start 2026-01-01 --out sample-data --seed 42

Output:
  sample-data/campaigns.csv
  sample-data/day=YYYY-MM-DD/events.csv
"""
import argparse
import csv
import random
from datetime import date, datetime, time, timedelta
from pathlib import Path

CAMPAIGN_NAMES = ["January Newsletter", "Product Tips",
                  "Offer Mailing", "Launch Announcement",
                  "Weekly Digest"]


def at(day: date, rng: random.Random, hour_lo=8, hour_hi=20) -> str:
    t = time(rng.randint(hour_lo, hour_hi), rng.randint(0, 59), rng.randint(0, 59))
    return datetime.combine(day, t).strftime("%Y-%m-%dT%H:%M:%SZ")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--recipients", type=int, default=300)
    ap.add_argument("--start", default="2026-01-01")
    ap.add_argument("--out", default="sample-data")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    rng = random.Random(args.seed)
    start = date.fromisoformat(args.start)
    recipients = [f"r{i:03d}" for i in range(1, args.recipients + 1)]
    campaigns = []
    eid = 0
    total = 0

    for offset in range(args.days):
        day = start + timedelta(days=offset)
        events = []

        for slot in range(2):
            cid = f"C{offset + 1:02d}{slot + 1}"
            campaigns.append([cid, rng.choice(CAMPAIGN_NAMES), "email",
                              day.isoformat()])
            audience = rng.sample(recipients,
                                  int(len(recipients) * rng.uniform(0.4, 0.7)))
            for person in audience:
                eid += 1
                events.append([f"e{eid}", "sent", cid, person, at(day, rng, 8, 10)])
                if rng.random() < 0.02:
                    eid += 1
                    events.append([f"e{eid}", "bounce", cid, person, at(day, rng, 8, 10)])
                    continue
                opened = False
                if rng.random() < 0.45:
                    opened = True
                    eid += 1
                    events.append([f"e{eid}", "open", cid, person, at(day, rng)])
                    if rng.random() < 0.15:  # repeat open
                        eid += 1
                        events.append([f"e{eid}", "open", cid, person, at(day, rng)])
                if opened and rng.random() < 0.25:
                    eid += 1
                    events.append([f"e{eid}", "click", cid, person, at(day, rng)])
                if opened and rng.random() < 0.01:
                    eid += 1
                    events.append([f"e{eid}", "unsubscribe", cid, person, at(day, rng)])

        # Feed mess: duplicate about 1% of today's events.
        for row in list(events):
            if rng.random() < 0.01:
                events.append(list(row))
        # Late events: a few opens timestamped yesterday,
        # arriving in today's batch.
        for _ in range(rng.randint(0, 4)):
            if offset > 0:
                eid += 1
                yday = day - timedelta(days=1)
                events.append([f"e{eid}", "open", campaigns[-4][0],
                               rng.choice(recipients), at(yday, rng)])

        folder = Path(args.out) / f"day={day.isoformat()}"
        folder.mkdir(parents=True, exist_ok=True)
        with open(folder / "events.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["event_id", "event_type", "campaign_id",
                        "recipient_id", "event_ts"])
            w.writerows(events)
        total += len(events)
        print(f"{day}: arrived {len(events)} events")

    with open(Path(args.out) / "campaigns.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["campaign_id", "campaign_name", "channel", "send_date"])
        w.writerows(campaigns)
    print(f"TOTAL: {total} events, {len(campaigns)} campaigns in {args.out}")


if __name__ == "__main__":
    main()
