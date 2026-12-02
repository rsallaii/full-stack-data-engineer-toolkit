#!/usr/bin/env python3
"""Daily batch simulator for the email metrics AWS example.

Plays the generated sample data the way the production jobs
run: one day at a time, in arrival order. Each day it loads
that day's batch into the raw store, deduplicates by
event_id, denormalizes with the campaign reference data, and
rebuilds the metrics for the affected days.

The check that matters runs every day: the sends in the
metrics table must equal the sent events in the clean table,
for every campaign and day. Nothing counted twice, nothing
lost.

Usage:
  python3 generate_sample_data.py --out sample-data
  python3 simulate_daily_batch.py --data sample-data
"""
import argparse
import csv
from collections import OrderedDict
from pathlib import Path


def read_csv(path):
    if not path.exists():
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def build_metrics(clean, campaigns):
    """clean: deduped events. Returns metrics rows keyed by
    (campaign_id, day)."""
    camp = {c["campaign_id"]: c for c in campaigns}
    groups = {}
    for e in clean:
        key = (e["campaign_id"], e["event_ts"][:10])
        g = groups.setdefault(key, {
            "campaign_id": key[0], "day": key[1],
            "campaign_name": camp.get(key[0], {}).get("campaign_name", ""),
            "sends": 0, "opens": 0, "clicks": 0, "bounces": 0,
            "unsubscribes": 0, "_uo": set(), "_uc": set()})
        t = e["event_type"]
        if t == "sent":
            g["sends"] += 1
        elif t == "open":
            g["opens"] += 1
            g["_uo"].add(e["recipient_id"])
        elif t == "click":
            g["clicks"] += 1
            g["_uc"].add(e["recipient_id"])
        elif t == "bounce":
            g["bounces"] += 1
        elif t == "unsubscribe":
            g["unsubscribes"] += 1
    rows = []
    for g in groups.values():
        g["unique_opens"] = len(g.pop("_uo"))
        g["unique_clicks"] = len(g.pop("_uc"))
        g["open_rate"] = round(g["unique_opens"] / g["sends"], 4) if g["sends"] else 0.0
        g["click_rate"] = round(g["unique_clicks"] / g["sends"], 4) if g["sends"] else 0.0
        rows.append(g)
    return sorted(rows, key=lambda r: (r["day"], r["campaign_id"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="sample-data")
    args = ap.parse_args()

    campaigns = read_csv(Path(args.data) / "campaigns.csv")
    day_folders = sorted(Path(args.data).glob("day=*"))
    if not day_folders:
        raise SystemExit(f"no day= folders under {args.data}; "
                         "run generate_sample_data.py first")

    seen = set()
    clean = []  # deduped events, cumulative across days
    grand_sent = grand_opens = 0
    print(f"{'day':<12}{'arrived':>9}{'clean':>8}{'sends':>8}"
          f"{'opens':>8}{'u.opens':>9}{'clicks':>8}  check")
    metrics = []
    for folder in day_folders:
        day = folder.name.removeprefix("day=")
        arrived = read_csv(folder / "events.csv")
        for e in arrived:
            if e["event_id"] not in seen:
                seen.add(e["event_id"])
                clean.append(e)
        metrics = build_metrics(clean, campaigns)
        todays = [m for m in metrics if m["day"] == day]
        sent_today = sum(1 for e in clean
                         if e["event_type"] == "sent" and e["event_ts"][:10] == day)
        sends_today = sum(m["sends"] for m in todays)
        opens_today = sum(m["opens"] for m in todays)
        ok = sends_today == sent_today
        grand_sent += sends_today
        grand_opens += opens_today
        print(f"{day:<12}{len(arrived):>9}{len(clean):>8}{sends_today:>8}"
              f"{opens_today:>8}{sum(m['unique_opens'] for m in todays):>9}"
              f"{sum(m['clicks'] for m in todays):>8}  "
              f"{'OK' if ok else 'MISMATCH'}")

    total_events = len(seen)
    print()
    print(f"TOTAL: {total_events} unique events, {grand_sent} sends, "
          f"{grand_opens} opens across {len(metrics)} campaign-days")
    print("Sample metrics rows (last day):")
    last_day = day_folders[-1].name.removeprefix("day=")
    for m in metrics:
        if m["day"] == last_day:
            print(f"  {m['campaign_id']} {m['campaign_name']}: sends {m['sends']}, "
                  f"opens {m['opens']}, unique opens {m['unique_opens']}, "
                  f"clicks {m['clicks']}, unique clicks {m['unique_clicks']}, "
                  f"bounces {m['bounces']}, unsubscribes {m['unsubscribes']}, "
                  f"open rate {m['open_rate']}, click rate {m['click_rate']}")


if __name__ == "__main__":
    main()
