# Customer journey measurement on AWS: a walkthrough

Status: draft snapshot
Target: AWS (mapping version 0.1)
Spec version: 0.1
Date: 1 Dec 2026

This is a learning document. It builds the customer journey
measurement pipeline on AWS from nothing, in the order an
engineer would actually do it, and explains each step before
showing it:

1. Create the infrastructure with Terraform.
2. Generate sample data with an event simulator, so there is
   something realistic to process before any real feed exists.
3. Upload the batches to S3.
4. Create the tables.
5. Process the data, step by step, with the query for each
   step and a check for each result.
6. See who needs which permissions, and clean up.

Everything stays as simple as the problem allows: one bucket,
one database, eight tables, plain SQL, one Terraform file.
Where this walkthrough simplifies something a production
system would do differently, it says so.

**Prerequisites**: an AWS account, Terraform and the AWS CLI
installed and configured, Python 3 for the simulator. All
queries are Athena SQL unless a step says otherwise.

**What the pipeline does** (from the pipeline spec): credit
each purchase to the last touchpoint before it for the same
person, inside a 3 day window, and publish per campaign per
day totals where credited plus unattributed always equals
total purchase revenue.

```text
simulator > landing (S3) > raw tables > clean tables
          > eligible touchpoints > user journeys
          > attributed revenue > campaign totals > reporting
```

> **Disclaimer: well-formed events only.** This walkthrough
> assumes every event that arrives is well formed: ids
> present, timestamps sane, amounts positive, channels known.
> The simulator guarantees that, which keeps the example
> focused on the measurement logic. Real feeds are not so
> kind. A production pipeline needs a validation stage
> between the raw and clean tables that checks each row
> against stated rules and quarantines the failures in a
> rejects table, with the failed rule named on each row, so a
> broken feed is visible instead of silently smaller. The
> pipeline spec includes that stage; this example
> deliberately leaves it out, and nothing here should be read
> as a claim that malformed data can be ignored in
> production.

## Part 1: Infrastructure with Terraform

Infrastructure is code here, not console clicks, so the
whole setup can be reviewed, repeated and deleted. The file
is `terraform/main.tf` in this folder: one file, no modules,
every resource visible. It creates four things:

| Resource | Why it exists |
|---|---|
| S3 bucket | All data lives here: landing batches, table storage, query output |
| Glue database `cjm` | The catalogue the tables register in (tables themselves are created in Part 3, so their definitions stay in readable SQL) |
| IAM role `cjm-processing` | The jobs run as this role: read and write this bucket and this database, nothing else |
| IAM role `cjm-analyst` | Read only: run Athena queries, read the results prefix |

The bucket layout uses prefixes (S3 has no real folders):

```text
landing/         day batches, exactly as the simulator wrote them
raw/             raw tables
clean/           clean and eligible tables
results/         attributed revenue, campaign totals
athena-results/  Athena query output
```

To create it:

```bash
cd terraform
terraform init
terraform plan  -var="bucket_name=cjm-example-<your-suffix>"
terraform apply -var="bucket_name=cjm-example-<your-suffix>"
```

Bucket names are globally unique, so pick your own suffix.
`terraform apply` prints the bucket name, the database name
and both role ARNs; keep the bucket name handy, every later
part uses it.

**Permissions for this part**: the identity running Terraform
needs to create an S3 bucket, a Glue database and IAM roles
and policies. In a learning account that is usually an admin
user; in a shared account, ask for exactly those four
create permissions, scoped if your organisation requires it.
The two roles Terraform creates are covered in Part 6.

## Part 2: The event simulator

A pipeline with no data teaches nothing, and real feeds take
weeks to arrange. So the walkthrough starts with a
simulator, `generate_sample_data.py` in this folder, that
produces what the real sources would: **one batch per day**.

Each run writes folders like this:

```text
sample-data/
  day=2026-01-01/touchpoints.csv
  day=2026-01-01/revenue_events.csv
  day=2026-01-02/...
```

A touchpoint row is one recorded interaction; a revenue row
is one purchase:

```csv
touchpoint_id,identity_key,channel,campaign_id,interaction,event_ts
t182,p001,email,Offer Mailing,open,2026-01-03T15:08:40Z
t183,p002,organic web,,session,2026-01-03T17:53:59Z

transaction_id,identity_key,amount,currency,event_ts
x5,p025,120,USD,2026-01-03T15:41:50Z
```

The data is shaped, not random noise, because each shape
exists to teach a later step:

- **Engagement drives purchases.** A person who clicked or
  interacted in the last 7 days is far more likely to buy, so
  journeys look real and last touch has something to credit.
- **Some buyers are invisible.** About 15% of people never
  appear in any feed (a friend told them, a podcast mentioned
  the product). They still buy. Their purchases are what the
  unattributed bucket is for.
- **The mess is deliberate.** Roughly 1% of touchpoint rows
  are delivered twice (Part 4, deduplication). A few
  touchpoints each day are timestamped yesterday but arrive
  today (Part 5, reruns). Every email generates opens, which
  are recorded but must never earn credit (Part 4,
  eligibility).

Run it:

```bash
python3 generate_sample_data.py --days 14 --persons 120 \
    --start 2026-01-01 --out sample-data --seed 42
```

With the seed above you get 1,296 touchpoint rows and 110
purchases across 14 days. Change the seed and the numbers
change; the shape does not.

### Upload the batches to S3

The landing prefix mirrors the local layout, one folder per
arrival day:

```bash
aws s3 sync sample-data/ s3://<your-bucket>/landing/
```

That is the whole ingestion contract: whoever produces data,
human or system, drops day batches in `landing/day=YYYY-MM-DD/`
and the pipeline takes it from there.

## Part 3: Create the tables

Tables are Apache Iceberg tables registered in the Glue
database. Iceberg earns its place for one reason: the
pipeline deletes and rewrites a day's output when late data
arrives, and plain file formats cannot delete rows. Athena
creates and queries Iceberg tables with ordinary SQL.

Eight tables. Raw tables keep events exactly as received and
are never edited downstream; every later table is rebuilt
from them.

| Table | One row is | Lives under |
|---|---|---|
| `touchpoints_raw` | one received touchpoint row, duplicates included | `raw/touchpoints/` |
| `revenue_events_raw` | one received purchase row | `raw/revenue-events/` |
| `touchpoints_clean` | one real touchpoint (deduplicated) | `clean/touchpoints/` |
| `revenue_events_clean` | one real purchase (deduplicated) | `clean/revenue-events/` |
| `touchpoints_eligible` | one touchpoint that can earn credit | `clean/touchpoints-eligible/` |
| `user_journeys` | one purchase, with its preceding touchpoints as an ordered list | `clean/user-journeys/` |
| `attributed_revenue` | one purchase, with its credited touchpoint or none | `results/attributed-revenue/` |
| `campaign_totals_daily` | one campaign's credited total for one day and currency | `results/campaign-totals/` |

Run this DDL once in Athena (replace `<your-bucket>`):

```sql
CREATE TABLE cjm.touchpoints_raw (
  touchpoint_id string, identity_key string, channel string,
  campaign_id string, interaction string,
  event_ts timestamp, arrival_day date
)
PARTITIONED BY (arrival_day)
LOCATION 's3://<your-bucket>/raw/touchpoints/'
TBLPROPERTIES ('table_type' = 'ICEBERG');

CREATE TABLE cjm.revenue_events_raw (
  transaction_id string, identity_key string,
  amount decimal(12,2), currency string,
  event_ts timestamp, arrival_day date
)
PARTITIONED BY (arrival_day)
LOCATION 's3://<your-bucket>/raw/revenue-events/'
TBLPROPERTIES ('table_type' = 'ICEBERG');

CREATE TABLE cjm.touchpoints_clean (
  touchpoint_id string, identity_key string, channel string,
  campaign_id string, interaction string,
  event_ts timestamp, event_day date
)
PARTITIONED BY (event_day)
LOCATION 's3://<your-bucket>/clean/touchpoints/'
TBLPROPERTIES ('table_type' = 'ICEBERG');

CREATE TABLE cjm.revenue_events_clean (
  transaction_id string, identity_key string,
  amount decimal(12,2), currency string,
  event_ts timestamp, event_day date
)
PARTITIONED BY (event_day)
LOCATION 's3://<your-bucket>/clean/revenue-events/'
TBLPROPERTIES ('table_type' = 'ICEBERG');

CREATE TABLE cjm.touchpoints_eligible (
  touchpoint_id string, identity_key string, channel string,
  campaign_id string, interaction string,
  event_ts timestamp, event_day date
)
PARTITIONED BY (event_day)
LOCATION 's3://<your-bucket>/clean/touchpoints-eligible/'
TBLPROPERTIES ('table_type' = 'ICEBERG');

CREATE TABLE cjm.user_journeys (
  transaction_id string, identity_key string,
  amount decimal(12,2), currency string,
  event_ts timestamp,
  touchpoints array<struct<touchpoint_id:string,
    channel:string, campaign_id:string, event_ts:timestamp>>,
  touchpoint_count int, event_day date
)
PARTITIONED BY (event_day)
LOCATION 's3://<your-bucket>/clean/user-journeys/'
TBLPROPERTIES ('table_type' = 'ICEBERG');

CREATE TABLE cjm.attributed_revenue (
  transaction_id string, touchpoint_id string,
  campaign_id string, credited_amount decimal(12,2),
  model string, event_day date
)
PARTITIONED BY (event_day)
LOCATION 's3://<your-bucket>/results/attributed-revenue/'
TBLPROPERTIES ('table_type' = 'ICEBERG');

CREATE TABLE cjm.campaign_totals_daily (
  campaign_label string, day date, currency string,
  credited_amount decimal(12,2)
)
PARTITIONED BY (day)
LOCATION 's3://<your-bucket>/results/campaign-totals/'
TBLPROPERTIES ('table_type' = 'ICEBERG');
```

**Check**: `SHOW TABLES IN cjm;` lists all eight.

## Part 4: Process the data, step by step

Seven steps, run in order, once per day. Each step below
says what it does, shows its query, and gives a check with
the result the sample data (seed 42) produces. `{day}` is
the day being processed, for example `2026-01-03`.

How these steps map to the pipeline spec's nine stages:
steps 1 to 6 here are stages 1 to 7 there, with two
differences. The spec's validation stage is the one this
example omits (see the disclaimer at the top). And the
spec's last two stages, access and publish, are not queries:
access is the analyst role in Part 6, and publish is covered
at the end of Part 5.

Every step deletes its own output for the affected days
before inserting. That single habit is what makes reruns
safe: run any step twice, get the same result once.

### Step 1: Land the batch into the raw tables

Two staging tables read the landing CSVs; two inserts copy
them into the raw tables, stamped with the arrival day. No
filtering here: raw means as received, duplicates included,
because every later decision must be replayable.

```sql
CREATE EXTERNAL TABLE IF NOT EXISTS staging.touchpoints_csv (
  touchpoint_id string, identity_key string, channel string,
  campaign_id string, interaction string, event_ts timestamp
)
PARTITIONED BY (arrival_day date)
ROW FORMAT SERDE csv
LOCATION 's3://<your-bucket>/landing/'
TBLPROPERTIES ('skip.header.line.count' = '1');

-- (staging.revenue_events_csv is the same shape over the
-- revenue columns: transaction_id, identity_key, amount,
-- currency, event_ts)

INSERT INTO cjm.touchpoints_raw
SELECT *, DATE '{day}' FROM staging.touchpoints_csv
WHERE arrival_day = DATE '{day}';

INSERT INTO cjm.revenue_events_raw
SELECT *, DATE '{day}' FROM staging.revenue_events_csv
WHERE arrival_day = DATE '{day}';
```

In production the staging partitions are registered by a
Glue crawler or `MSCK REPAIR TABLE`; the inserts are the
same either way.

**Check** (after landing all 14 days):
`SELECT COUNT(*) FROM cjm.touchpoints_raw;` gives **1,296**,
the exact number of rows the simulator wrote, duplicates
included.

### Step 2: Deduplicate into the clean tables

Clean is rebuilt from all of raw each run: one row per id,
first received wins. Rebuilding (rather than appending) is
what lets a duplicate arriving a day late, or a late event
for an earlier day, land in exactly one place.

```sql
DELETE FROM cjm.touchpoints_clean;

INSERT INTO cjm.touchpoints_clean
SELECT touchpoint_id, identity_key, channel, campaign_id,
       interaction, event_ts, CAST(event_ts AS DATE)
FROM (
  SELECT *, ROW_NUMBER() OVER (
    PARTITION BY touchpoint_id
    ORDER BY arrival_day, event_ts
  ) AS rn
  FROM cjm.touchpoints_raw
)
WHERE rn = 1;
```

`revenue_events_clean` is the same query over
`revenue_events_raw`, partitioned by transaction_id.

**Check**: `SELECT COUNT(*) FROM cjm.touchpoints_clean;`
gives **1,290**: the 1,296 arrived rows minus the 6
duplicates the simulator planted.

### Step 3: Select the eligible touchpoints

Not every recorded interaction can earn credit. The channel
rules from the spec, as one filter: email counts on click,
organic web on session, in-app on interaction. Opens stay in
the clean table, recorded and queryable, and never reach
attribution. This step is the whole reason the simulator
generates opens.

```sql
DELETE FROM cjm.touchpoints_eligible;

INSERT INTO cjm.touchpoints_eligible
SELECT * FROM cjm.touchpoints_clean
WHERE (channel = 'email'       AND interaction = 'click')
   OR (channel = 'organic web' AND interaction = 'session')
   OR (channel = 'in-app'       AND interaction = 'interaction');
```

**Check**: `SELECT COUNT(*) FROM cjm.touchpoints_eligible;`
gives **788**. The other 502 clean rows are the email opens.

### Step 4: Build the user journeys table

Now the join, done once and stored. For each purchase on
`{day}`, collect the person's eligible touchpoints inside
the 3 days before it into a list, in time order, and write
one row: the purchase plus its journey. This table is the
pipeline's centre of gravity: analysts can read actual
journeys from it, and attribution (next step) becomes a
small query over it instead of another join.

```sql
DELETE FROM cjm.user_journeys WHERE event_day = DATE '{day}';

INSERT INTO cjm.user_journeys
SELECT r.transaction_id, r.identity_key, r.amount, r.currency,
       r.event_ts,
       filter(
         array_agg(
           CAST(ROW(t.touchpoint_id, t.channel, t.campaign_id,
                    t.event_ts)
                AS ROW(touchpoint_id VARCHAR, channel VARCHAR,
                       campaign_id VARCHAR, event_ts TIMESTAMP))
           ORDER BY t.event_ts
         ),
         e -> e.touchpoint_id IS NOT NULL
       ) AS touchpoints,
       COUNT(t.touchpoint_id) AS touchpoint_count,
       CAST(r.event_ts AS DATE) AS event_day
FROM cjm.revenue_events_clean r
LEFT JOIN cjm.touchpoints_eligible t
  ON t.identity_key = r.identity_key
 AND t.event_ts >= r.event_ts - INTERVAL '3' DAY
 AND t.event_ts <  r.event_ts
WHERE CAST(r.event_ts AS DATE) = DATE '{day}'
GROUP BY r.transaction_id, r.identity_key, r.amount,
         r.currency, r.event_ts;
```

Three things to notice. The `LEFT JOIN` plus the `filter`
is what gives a purchase with no touchpoints an **empty
list** rather than no row: every purchase gets a journey.
The window test is on or after (`>=`) the start and strictly
before (`<`) the purchase: a touchpoint exactly 3 days
earlier is in the journey, one at the purchase moment is
not. And the list is ordered by time, which is what makes
the next step trivial.

**Check**: after processing all 14 days,
`SELECT COUNT(*) FROM cjm.user_journeys;` gives **110**, one
row per purchase;
`SELECT SUM(touchpoint_count) FROM cjm.user_journeys;`
gives **195** touchpoints across all journeys, and
`SELECT COUNT(*) FROM cjm.user_journeys WHERE touchpoint_count = 0;`
gives **9**: the journeys with an empty list, which are
exactly the unattributed purchases.

### Step 5: Attribute the day's purchases, from the journeys

Final attribution is now a read of the journey table, with
no join at all. The list is in time order and arrays are
1-indexed, so the last touchpoint is element
`touchpoint_count`. An empty list produces the unattributed
row, with the touchpoint columns empty, from the same query:

```sql
DELETE FROM cjm.attributed_revenue WHERE event_day = DATE '{day}';

INSERT INTO cjm.attributed_revenue
SELECT transaction_id,
       CASE WHEN touchpoint_count > 0
            THEN touchpoints[touchpoint_count].touchpoint_id
       END AS touchpoint_id,
       CASE WHEN touchpoint_count > 0
            THEN touchpoints[touchpoint_count].campaign_id
       END AS campaign_id,
       amount AS credited_amount,
       'last_touch' AS model,
       event_day
FROM cjm.user_journeys
WHERE event_day = DATE '{day}';
```

This is the payoff of building journeys first: changing the
model no longer means rebuilding anything. First touch is
element 1. Equal split unnests the list and divides. The
journeys stay the same; only this small query changes.

**Check**: `SELECT COUNT(*) FROM cjm.attributed_revenue;`
gives **110**, exactly one row per purchase, and the rows
with an empty touchpoint are the same 4 journeys whose list
was empty.

### Step 6: Build the day's campaign totals

Group the day's attributed rows into the published table.
The campaign label is decided here and nowhere else: no
touchpoint means `unattributed`; a credited touchpoint with
no campaign (an organic web session) is labelled
`(organic web)` rather than left blank, so no published row
ever has an empty campaign.

```sql
DELETE FROM cjm.campaign_totals_daily WHERE day = DATE '{day}';

INSERT INTO cjm.campaign_totals_daily
SELECT CASE
         WHEN a.touchpoint_id IS NULL THEN 'unattributed'
         WHEN a.campaign_id = '' THEN '(organic web)'
         ELSE a.campaign_id
       END AS campaign_label,
       a.event_day AS day,
       r.currency,
       SUM(a.credited_amount) AS credited_amount
FROM cjm.attributed_revenue a
JOIN cjm.revenue_events_clean r
  ON r.transaction_id = a.transaction_id
WHERE a.event_day = DATE '{day}'
GROUP BY 1, 2, 3;
```

**Check**: `SELECT * FROM cjm.campaign_totals_daily WHERE day = DATE '2026-01-10' ORDER BY credited_amount DESC;`
shows that day's campaigns, with `(organic web)` and
`unattributed` as their own rows.

### Step 7: Reconcile before publishing

The guard that makes the totals trustworthy: the day's
published total must equal the day's actual purchase revenue
exactly. If this query returns a row, stop: do not publish,
find the difference first.

```sql
SELECT t.day, t.published_total, r.actual_total
FROM (SELECT day, SUM(credited_amount) AS published_total
      FROM cjm.campaign_totals_daily
      WHERE day = DATE '{day}' GROUP BY day) t
FULL JOIN (SELECT CAST(event_ts AS DATE) AS day,
                  SUM(amount) AS actual_total
           FROM cjm.revenue_events_clean
           WHERE CAST(event_ts AS DATE) = DATE '{day}'
           GROUP BY 1) r
  ON r.day = t.day
WHERE t.published_total IS DISTINCT FROM r.actual_total;
```

**Check**: with the sample data this returns **no rows** for
every day, and across all 14 days the totals sum to
**10,565**, the simulator's exact purchase revenue: 9,722
credited, 843 unattributed (8%).

## Part 5: Run it as a daily batch

The daily run is steps 1 to 7 in order, with the day as the
only parameter. In production each step is a Glue job running
the same SQL, chained by an EventBridge schedule; the jobs
run as the `cjm-processing` role from Part 1. (Creating the
jobs themselves is the natural next step after this
walkthrough; the SQL does not change.) Publishing is the
last act of the run: a QuickSight dataset on
`campaign_totals_daily` through Athena, refreshed only after
Step 7's reconciliation check passes for the day.

Two operational facts worth learning here:

- **Reruns are boring, by design.** Late data for Tuesday
  arrives Thursday: rerun steps 1 to 7 with `{day}` set to
  Tuesday, then Wednesday and Thursday if their attribution
  could change (it can: a late touchpoint can steal credit
  from a later one). Because every step deletes before it
  inserts, the rerun replaces the day instead of doubling it.
- **The local stand-in.** `simulate_daily_batch.py` in this
  folder runs the same logic without AWS: it plays the
  generated day folders in arrival order, builds each day's
  journeys in memory (rather than as a table), attributes
  from them, and checks reconciliation after every day. Use
  it to see the batch rhythm before wiring up Glue.

```bash
python3 simulate_daily_batch.py --data sample-data
```

## Part 6: Permissions

Three identities touch this system. Each gets the least it
needs:

| Who | Can do | Why |
|---|---|---|
| The engineer running Terraform | Create the bucket, the Glue database, and IAM roles and policies | One time setup (Part 1) |
| `cjm-processing` (the jobs) | Read and write the data bucket, read and write tables in `cjm`, write logs | Runs steps 1 to 7; it cannot read any other bucket or database |
| `cjm-analyst` (people querying) | Run Athena queries, read the catalogue, read the `results/` prefix, write only Athena's own output | Reporting reads totals and attributed revenue; raw data stays out of reach |

Two habits to keep: roles are scoped to this bucket and
database in `terraform/main.tf`, never `*` on S3; and nobody
queries as the processing role, because the role that can
rewrite history should never be the role that reads it.

## Part 7: Clean up

```bash
aws s3 rm s3://<your-bucket> --recursive
cd terraform && terraform destroy -var="bucket_name=cjm-example-<your-suffix>"
```

## What is verified, and what is not

The simulator and the batch simulator run, and their outputs
are the check numbers quoted above. The golden evals in the
pipeline's `evals/` folder pass against the same logic,
including the window boundary case added on 2 Dec 2026. The
Terraform passes `terraform fmt -check` and
`terraform validate` against the AWS provider (checked
2 Dec 2026, Terraform 1.9.8, AWS provider 5.100.0). The
Terraform and the Athena SQL have **not yet been applied in
a real AWS account**; running Parts 1 to 5 end to end in one
is the remaining step before this example can be called
production verified.
