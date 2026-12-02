#!/usr/bin/env python3
"""Reference eval runner for the customer journey measurement
pipeline (spec v0.1).

System-agnostic: it executes the spec semantics directly on
the golden fixtures in this folder and checks each eval in
the pipeline spec. An implementation on a target system
passes the same evals when its outputs match the expected
files for the same fixtures.
"""
import csv
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).parent
WINDOW = timedelta(days=3)
ELIGIBLE = {"email": {"click"}, "organic web": {"session"}, "in-app": {"interaction"}}
results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


def load(name):
    with open(HERE / name, newline="") as f:
        return list(csv.DictReader(f))


def ts(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def run_pipeline(touchpoints, revenue):
    # Stage: deduplication by id, keep first
    seen, deduped = set(), []
    for t in touchpoints:
        if t["touchpoint_id"] not in seen:
            seen.add(t["touchpoint_id"])
            deduped.append(t)
    seen, deduped_rev = set(), []
    for r in revenue:
        if r["transaction_id"] not in seen:
            seen.add(r["transaction_id"])
            deduped_rev.append(r)
    # Stage: eligibility per channel
    eligible = [t for t in deduped if t["interaction"] in ELIGIBLE.get(t["channel"], set())]
    # Stage: user journeys, one row per purchase, touchpoints
    # in time order inside the window
    journey_lists = {}
    journeys = []
    for r in deduped_rev:
        when = ts(r["event_ts"])
        js = sorted(
            (t for t in eligible
             if t["identity_key"] == r["identity_key"]
             and when - WINDOW <= ts(t["event_ts"]) < when),
            key=lambda t: ts(t["event_ts"]),
        )
        journey_lists[r["transaction_id"]] = js
        journeys.append(OrderedDict([
            ("transaction_id", r["transaction_id"]),
            ("touchpoints", ">".join(t["touchpoint_id"] for t in js)),
            ("touchpoint_count", str(len(js))),
        ]))
    exp_order = {r["transaction_id"]: r["event_ts"][:10] for r in deduped_rev}
    journeys.sort(key=lambda j: (exp_order[j["transaction_id"]], j["transaction_id"]))
    # Stage: attribution, last touch, from the journeys only
    attributed = []
    for r in deduped_rev:
        js = journey_lists[r["transaction_id"]]
        row = OrderedDict([
            ("transaction_id", r["transaction_id"]),
            ("touchpoint_id", ""), ("campaign_id", ""),
            ("credited_amount", r["amount"]), ("model", "last_touch"),
            ("day", r["event_ts"][:10]),
        ])
        if js:
            row["touchpoint_id"] = js[-1]["touchpoint_id"]
            row["campaign_id"] = js[-1]["campaign_id"]
        attributed.append(row)
    attributed.sort(key=lambda r: (r["day"], r["transaction_id"]))
    # Stage: totals per campaign per day per currency
    cur = {r["transaction_id"]: r["currency"] for r in deduped_rev}
    groups = OrderedDict()
    for a in attributed:
        camp = a["campaign_id"] if a["touchpoint_id"] else "unattributed"
        key = (camp, a["day"], cur[a["transaction_id"]])
        groups[key] = groups.get(key, 0) + int(a["credited_amount"])
    totals = [OrderedDict([("campaign_id", k[0]), ("day", k[1]),
                            ("currency", k[2]), ("credited_amount", str(v))])
              for k, v in sorted(groups.items(), key=lambda kv: (kv[0][1], kv[0][0]))]
    return deduped, eligible, journeys, attributed, totals


def main():
    touchpoints = load("touchpoints.csv")
    revenue = load("revenue_events.csv")
    deduped, eligible, journeys, attributed, totals = run_pipeline(touchpoints, revenue)

    check("dedupe: repeated touchpoint counted once", len(deduped) == 8,
          f"{len(deduped)} unique touchpoints of {len(touchpoints)} rows")
    check("eligibility: email open recorded, never eligible",
          len(eligible) == 7 and all(t["touchpoint_id"] != "t1" for t in eligible),
          f"{len(eligible)} eligible touchpoints")

    exp_journeys = load("expected_journeys.csv")
    got_journeys = [{k: str(v) for k, v in j.items()} for j in journeys]
    check("journeys: rows match the golden file", got_journeys == exp_journeys,
          "one row per purchase, touchpoints in time order" if got_journeys == exp_journeys
          else f"got {got_journeys}")

    by_id = {j["transaction_id"]: j["touchpoints"] for j in got_journeys}
    check("window boundary: exactly 3 days in, 3 days plus an hour out",
          by_id.get("x5") == "t7" and by_id.get("x6") == "",
          "x5 keeps its boundary touchpoint, x6 is unattributed")

    exp_attr = load("expected_attributed.csv")
    got_attr = [{k: str(v) for k, v in a.items()} for a in attributed]
    check("attribution: rows match the golden file", got_attr == exp_attr,
          "last touch, window and unattributed as expected" if got_attr == exp_attr
          else f"got {got_attr}")

    exp_tot = load("expected_totals.csv")
    got_tot = [{k: str(v) for k, v in t.items()} for t in totals]
    check("totals: rows match the golden file", got_tot == exp_tot,
          "" if got_tot == exp_tot else f"got {got_tot}")

    total_in = sum(int(r["amount"]) for r in revenue)
    total_out = sum(int(t["credited_amount"]) for t in totals)
    check("reconciliation: credited plus unattributed equals 100%",
          total_in == total_out, f"{total_out} of {total_in}")

    _, _, _, attributed2, totals2 = run_pipeline(touchpoints, revenue)
    check("rerun safety: second run identical",
          attributed2 == attributed and totals2 == totals)

    failed = [n for n, ok, _ in results if not ok]
    print()
    print("ALL EVALS PASS" if not failed else f"FAILED: {failed}")
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
