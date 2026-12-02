#!/usr/bin/env python3
"""Daily batch simulator for the AWS worked example.

Plays the generated sample data the way the production jobs
run: one day at a time, in arrival order. Each day it loads
that day's batch into the raw store, cleans it
(deduplication), selects eligible touchpoints, builds that
day's journeys in memory, attributes from them, and rebuilds
that day's campaign totals.

The check that matters runs every day: credited plus
unattributed must equal the day's total purchase revenue.

Usage:
  python3 generate_sample_data.py --out sample-data
  python3 simulate_daily_batch.py --data sample-data
"""
import argparse
import csv
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from pathlib import Path

WINDOW = timedelta(days=3)
ELIGIBLE = {"email": {"click"}, "organic web": {"session"}, "in-app": {"interaction"}}


def ts(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def read_csv(path):
    if not path.exists():
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="sample-data")
    args = ap.parse_args()

    day_folders = sorted(Path(args.data).glob("day=*"))
    if not day_folders:
        raise SystemExit(f"no day= folders under {args.data}; "
                         "run generate_sample_data.py first")

    raw_r = []                     # everything arrived so far
    clean_t = []                   # deduped touchpoints, cumulative
    seen_t, seen_r = set(), set()  # dedupe keys across all days
    grand_in = grand_credited = 0

    print(f"{'day':<12}{'purchases':>10}{'revenue':>9}"
          f"{'credited':>10}{'unattr.':>9}  check")
    for folder in day_folders:
        day = folder.name.removeprefix("day=")
        # Load today's batch into raw.
        new_t = read_csv(folder / "touchpoints.csv")
        raw_r += read_csv(folder / "revenue_events.csv")
        # Clean: dedupe by id as rows arrive, so a duplicate
        # arriving on a later day is still one event, and the
        # clean store accumulates across days.
        for t in new_t:
            if t["touchpoint_id"] not in seen_t:
                seen_t.add(t["touchpoint_id"])
                clean_t.append(t)
        # Eligible touchpoints from everything known so far.
        eligible = [t for t in clean_t
                    if t["interaction"] in ELIGIBLE.get(t["channel"], set())]
        # Attribute today's purchases only (by event day).
        todays = []
        for r in raw_r:
            if r["transaction_id"] in seen_r:
                continue
            seen_r.add(r["transaction_id"])
            if r["event_ts"][:10] == day:
                todays.append(r)
        totals = OrderedDict()
        day_in = 0
        for r in todays:
            when = ts(r["event_ts"])
            day_in += int(r["amount"])
            cands = [t for t in eligible
                     if t["identity_key"] == r["identity_key"]
                     and when - WINDOW <= ts(t["event_ts"]) < when]
            if cands:
                last = max(cands, key=lambda t: ts(t["event_ts"]))
                camp = last["campaign_id"] or "(organic web)"
            else:
                camp = "unattributed"
            totals[camp] = totals.get(camp, 0) + int(r["amount"])
        day_credited = sum(v for k, v in totals.items() if k != "unattributed")
        day_unattr = totals.get("unattributed", 0)
        ok = day_credited + day_unattr == day_in
        grand_in += day_in
        grand_credited += day_credited
        print(f"{day:<12}{len(todays):>10}{day_in:>9}"
              f"{day_credited:>10}{day_unattr:>9}  "
              f"{'OK' if ok else 'MISMATCH'}")
        for camp, amt in sorted(totals.items(), key=lambda kv: -kv[1]):
            print(f"{'':<12}  {camp}: {amt}")

    print()
    print(f"TOTAL purchase revenue {grand_in}, credited {grand_credited}, "
          f"unattributed {grand_in - grand_credited} "
          f"({(grand_in - grand_credited) / grand_in:.0%} unattributed)"
          if grand_in else "no purchases generated")


if __name__ == "__main__":
    main()
