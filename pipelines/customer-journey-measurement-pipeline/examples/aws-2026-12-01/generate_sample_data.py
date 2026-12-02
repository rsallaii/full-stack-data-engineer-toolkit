#!/usr/bin/env python3
"""Sample data generator for the customer journey measurement
pipeline's AWS worked example.

Simulates how source data actually arrives: one batch per day.
Each day folder holds the touchpoints and revenue events that
ARRIVED that day. Event timestamps are usually that day, but
the generator deliberately includes the mess of real feeds:

- duplicate rows (a touchpoint delivered twice)
- late events (timestamped an earlier day, arriving today)
- email opens (recorded, never eligible for credit)
- purchases with no prior touchpoint (they land unattributed)

Purchases are not random noise: a person who clicked or
interacted in the last 7 days is much more likely to buy, so
the generated journeys have realistic shape and last touch has
something real to credit.

Usage:
  python3 generate_sample_data.py --days 14 --persons 120 \
      --start 2026-01-01 --out sample-data --seed 42

Output:
  sample-data/day=YYYY-MM-DD/touchpoints.csv
  sample-data/day=YYYY-MM-DD/revenue_events.csv
"""
import argparse
import csv
import random
from datetime import date, datetime, time, timedelta
from pathlib import Path

EMAIL_CAMPAIGNS = ["January Newsletter", "Product Tips", "Offer Mailing"]
INAPP_CAMPAIGNS = ["Upgrade Prompt", "Trial Ending Notice"]
PRICES = [49, 79, 99, 120, 149]


def at(day: date, rng: random.Random) -> str:
    t = time(rng.randint(7, 22), rng.randint(0, 59), rng.randint(0, 59))
    return datetime.combine(day, t).strftime("%Y-%m-%dT%H:%M:%SZ")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--persons", type=int, default=120)
    ap.add_argument("--start", default="2026-01-01")
    ap.add_argument("--out", default="sample-data")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    rng = random.Random(args.seed)
    start = date.fromisoformat(args.start)
    persons = [f"p{i:03d}" for i in range(1, args.persons + 1)]
    # About 15% of people never appear in any feed: they heard
    # about the product offline (a friend, a podcast, a
    # billboard). They can still buy, and their purchases are
    # exactly what the unattributed bucket exists for.
    ghosts = set(rng.sample(persons, max(1, int(0.15 * len(persons)))))
    recent_engagement = {}  # person -> date of last click/interaction
    tid = xid = 0
    total_t, total_r = 0, 0

    for offset in range(args.days):
        day = start + timedelta(days=offset)
        touchpoints, revenue = [], []

        for person in persons:
            if person in ghosts:
                if rng.random() < 0.02:
                    xid += 1
                    revenue.append([f"x{xid}", person, rng.choice(PRICES),
                                    "USD", at(day, rng)])
                continue
            engaged_recently = (
                person in recent_engagement
                and (day - recent_engagement[person]).days <= 7
            )
            # Email: sent to a rotating slice each day; opens and
            # clicks recorded as their own touchpoint rows.
            if rng.random() < 0.35:
                campaign = rng.choice(EMAIL_CAMPAIGNS)
                tid += 1
                touchpoints.append([f"t{tid}", person, "email", campaign,
                                    "open", at(day, rng)])
                if rng.random() < 0.30:
                    tid += 1
                    touchpoints.append([f"t{tid}", person, "email", campaign,
                                        "click", at(day, rng)])
                    recent_engagement[person] = day
            # Organic web: a session from search, no campaign.
            if rng.random() < 0.25:
                tid += 1
                touchpoints.append([f"t{tid}", person, "organic web", "",
                                    "session", at(day, rng)])
            # In-app: impressions are not generated as creditable
            # events in this feed; interactions are.
            if rng.random() < 0.20:
                tid += 1
                touchpoints.append([f"t{tid}", person, "in-app",
                                    rng.choice(INAPP_CAMPAIGNS),
                                    "interaction", at(day, rng)])
                recent_engagement[person] = day
            # Purchase: base rate low, much higher after engagement.
            p_buy = 0.10 if engaged_recently else 0.008
            if rng.random() < p_buy:
                xid += 1
                revenue.append([f"x{xid}", person, rng.choice(PRICES),
                                "USD", at(day, rng)])

        # Feed mess: duplicate about 1% of today's touchpoints.
        for row in list(touchpoints):
            if rng.random() < 0.01:
                touchpoints.append(list(row))
        # Late events: a few touchpoints timestamped yesterday,
        # arriving in today's batch.
        for _ in range(rng.randint(0, 3)):
            if offset > 0:
                tid += 1
                yday = day - timedelta(days=1)
                touchpoints.append([f"t{tid}", rng.choice(persons), "email",
                                    rng.choice(EMAIL_CAMPAIGNS), "click",
                                    at(yday, rng)])

        folder = Path(args.out) / f"day={day.isoformat()}"
        folder.mkdir(parents=True, exist_ok=True)
        with open(folder / "touchpoints.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["touchpoint_id", "identity_key", "channel",
                        "campaign_id", "interaction", "event_ts"])
            w.writerows(touchpoints)
        with open(folder / "revenue_events.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["transaction_id", "identity_key", "amount",
                        "currency", "event_ts"])
            w.writerows(revenue)
        total_t += len(touchpoints)
        total_r += len(revenue)
        print(f"{day}: arrived {len(touchpoints)} touchpoints, "
              f"{len(revenue)} revenue events")

    print(f"TOTAL: {total_t} touchpoints, {total_r} revenue events "
          f"in {args.out}")


if __name__ == "__main__":
    main()
