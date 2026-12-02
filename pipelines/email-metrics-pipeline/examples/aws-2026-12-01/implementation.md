# Email metrics on AWS: a walkthrough

Status: draft snapshot
Target: AWS (mapping version 0.1)
Spec version: 0.1
Date: 1 Dec 2026

This is a learning document. It builds the email metrics
pipeline on AWS from nothing, in the order an engineer would
actually do it, and explains each step before showing it:

1. Create the infrastructure with Terraform.
2. Generate sample data with an event simulator, so there is
   something realistic to process before any real feed exists.
3. Upload the batches to S3.
4. Create the tables.
5. Process the data, step by step, with the query for each
   step and a check for each result.
6. See who needs which permissions, and clean up.

Everything stays as simple as the problem allows: one bucket,
one database, five tables, plain SQL, one Terraform file.
Where this walkthrough simplifies something a production
system would do differently, it says so.

**Prerequisites**: an AWS account, Terraform and the AWS CLI
installed and configured, Python 3 for the simulator. All
queries are Athena SQL unless a step says otherwise.

**What the pipeline does** (from the pipeline spec): turn
raw email events into a published metrics table, per campaign
per day: sends, opens, unique opens, clicks, unique clicks,
bounces, unsubscribes, open rate and click rate, with one
definition of each metric used everywhere.

```text
simulator > landing (S3) > raw table > clean table
          > denormalized table > metrics table > reporting
```

> **Disclaimer: well-formed events only.** This walkthrough
> assumes every event that arrives is well formed: ids
> present, timestamps sane, event types known. The simulator
> guarantees that, which keeps the example focused on the
> metrics logic. Real feeds are not so kind. A production
> pipeline needs a validation stage between the raw and clean
> tables that checks each row against stated rules and
> quarantines the failures in a rejects table, with the
> failed rule named on each row, so a broken feed is visible
> instead of silently smaller. The pipeline spec includes
> that stage; this example deliberately leaves it out, and
> nothing here should be read as a claim that malformed data
> can be ignored in production.

## Part 1: Infrastructure with Terraform

Infrastructure is code here, not console clicks, so the
whole setup can be reviewed, repeated and deleted. The file
is `terraform/main.tf` in this folder: one file, no modules,
every resource visible. It creates four things:

| Resource | Why it exists |
|---|---|
| S3 bucket | All data lives here: landing batches, table storage, query output |
| Glue database `email_metrics` | The catalogue the tables register in (tables themselves are created in Part 3, so their definitions stay in readable SQL) |
| IAM role `email-metrics-processing` | The jobs run as this role: read and write this bucket and this database, nothing else |
| IAM role `email-metrics-analyst` | Read only: run Athena queries, read the results prefix |

The bucket layout uses prefixes (S3 has no real folders):

```text
landing/         day batches, exactly as the simulator wrote them
raw/             the raw table
clean/           clean and denormalized tables
results/         the metrics table
athena-results/  Athena query output
```

To create it:

```bash
cd terraform
terraform init
terraform plan  -var="bucket_name=email-metrics-example-<your-suffix>"
terraform apply -var="bucket_name=email-metrics-example-<your-suffix>"
```

Bucket names are globally unique, so pick your own suffix.
`terraform apply` prints the bucket name, the database name
and both role ARNs; keep the bucket name handy, every later
part uses it.

**Permissions for this part**: the identity running Terraform
needs to create an S3 bucket, a Glue database and IAM roles
and policies. In a learning account that is usually an admin
user; in a shared account, ask for exactly those four create
permissions, scoped if your organisation requires it. The two
roles Terraform creates are covered in Part 6.

## Part 2: The event simulator

A pipeline with no data teaches nothing, and real feeds take
weeks to arrange. So the walkthrough starts with a
simulator, `generate_sample_data.py` in this folder, that
produces what the real platform would: **one batch per day**
of email events, plus the campaign reference data.

Each run writes folders like this:

```text
sample-data/
  campaigns.csv
  day=2026-01-01/events.csv
  day=2026-01-02/events.csv
```

An event row is one thing that happened to one message; the
campaigns file is the reference data the denormalization
step joins on:

```csv
event_id,event_type,campaign_id,recipient_id,event_ts
e1095,sent,C031,r104,2026-01-03T10:41:50Z
e1096,sent,C031,r172,2026-01-03T10:33:53Z

campaign_id,campaign_name,channel,send_date
C011,January Newsletter,email,2026-01-01
```

Each day, two campaigns send to a slice of the recipient
list, and each send cascades the way real email does: a few
bounce, many open, some click, a few unsubscribe. The data
is shaped, not random noise, because each shape exists to
teach a later step:

- **Repeat opens.** Some recipients open the same message
  twice. That is what makes opens (2,409 in the sample run)
  differ from unique opens, the distinction the metrics
  definitions turn on.
- **Duplicates.** Roughly 1% of event rows are delivered
  twice (Part 4, deduplication).
- **Late events.** A few opens each day are timestamped
  yesterday but arrive today (Part 5, reruns).

Run it:

```bash
python3 generate_sample_data.py --days 14 --recipients 300 \
    --start 2026-01-01 --out sample-data --seed 42
```

With the seed above you get 7,946 event rows and 28 campaigns
across 14 days. Change the seed and the numbers change; the
shape does not.

### Upload the batches to S3

The landing prefix mirrors the local layout, one folder per
arrival day, with the campaigns file at the root:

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

Five tables. The raw table keeps events exactly as received
and is never edited downstream; every later table is rebuilt
from it.

| Table | One row is | Lives under |
|---|---|---|
| `campaigns` | one campaign: name, channel, send date (reference data) | `clean/campaigns/` |
| `events_raw` | one received event row, duplicates included | `raw/events/` |
| `events_clean` | one real event (deduplicated) | `clean/events/` |
| `events_denormalized` | one clean event, plus its campaign's name, channel and send date | `clean/events-denormalized/` |
| `campaign_metrics_daily` | one campaign's metrics for one day | `results/campaign-metrics/` |

Run this DDL once in Athena (replace `<your-bucket>`):

```sql
CREATE TABLE email_metrics.campaigns (
  campaign_id string, campaign_name string, channel string,
  send_date date
)
LOCATION 's3://<your-bucket>/clean/campaigns/'
TBLPROPERTIES ('table_type' = 'ICEBERG');

CREATE TABLE email_metrics.events_raw (
  event_id string, event_type string, campaign_id string,
  recipient_id string, event_ts timestamp, arrival_day date
)
PARTITIONED BY (arrival_day)
LOCATION 's3://<your-bucket>/raw/events/'
TBLPROPERTIES ('table_type' = 'ICEBERG');

CREATE TABLE email_metrics.events_clean (
  event_id string, event_type string, campaign_id string,
  recipient_id string, event_ts timestamp, event_day date
)
PARTITIONED BY (event_day)
LOCATION 's3://<your-bucket>/clean/events/'
TBLPROPERTIES ('table_type' = 'ICEBERG');

CREATE TABLE email_metrics.events_denormalized (
  event_id string, event_type string, campaign_id string,
  recipient_id string, event_ts timestamp,
  campaign_name string, channel string, send_date date,
  event_day date
)
PARTITIONED BY (event_day)
LOCATION 's3://<your-bucket>/clean/events-denormalized/'
TBLPROPERTIES ('table_type' = 'ICEBERG');

CREATE TABLE email_metrics.campaign_metrics_daily (
  campaign_id string, day date, sends int, opens int,
  unique_opens int, clicks int, unique_clicks int,
  bounces int, unsubscribes int,
  open_rate double, click_rate double
)
PARTITIONED BY (day)
LOCATION 's3://<your-bucket>/results/campaign-metrics/'
TBLPROPERTIES ('table_type' = 'ICEBERG');
```

**Check**: `SHOW TABLES IN email_metrics;` lists all five.

## Part 4: Process the data, step by step

Five steps, run in order, once per day. Each step below says
what it does, shows its query, and gives a check with the
result the sample data (seed 42) produces. `{day}` is the
day being processed, for example `2026-01-03`.

Every step deletes its own output for the affected days
before inserting. That single habit is what makes reruns
safe: run any step twice, get the same result once.

How these steps map to the pipeline spec's seven stages:
steps 1 to 4 here are stages 1 to 5 there, with one
difference: the spec's validation stage is the one this
example omits (see the disclaimer at the top). The spec's
last two stages, access and publish, are not queries: access
is the analyst role in Part 6, and publish is covered at the
end of Part 5.

### Step 1: Land the batch into the raw table

A staging table reads the landing CSVs; one insert copies
the day's events into the raw table, stamped with the
arrival day, and one insert loads the campaigns reference
data (once, or whenever it changes). No filtering here: raw
means as received, duplicates included, because every later
decision must be replayable.

```sql
CREATE EXTERNAL TABLE IF NOT EXISTS staging.events_csv (
  event_id string, event_type string, campaign_id string,
  recipient_id string, event_ts timestamp
)
PARTITIONED BY (arrival_day date)
ROW FORMAT SERDE csv
LOCATION 's3://<your-bucket>/landing/'
TBLPROPERTIES ('skip.header.line.count' = '1');

INSERT INTO email_metrics.events_raw
SELECT *, DATE '{day}' FROM staging.events_csv
WHERE arrival_day = DATE '{day}';

-- campaigns: a plain CSV load, rerun when reference data changes
INSERT INTO email_metrics.campaigns
SELECT * FROM staging.campaigns_csv;
```

In production the staging partitions are registered by a
Glue crawler or `MSCK REPAIR TABLE`; the inserts are the
same either way.

**Check** (after landing all 14 days):
`SELECT COUNT(*) FROM email_metrics.events_raw;` gives
**7,946**, the exact number of rows the simulator wrote,
duplicates included.

### Step 2: Deduplicate into the clean table

Clean is rebuilt from all of raw each run: one row per
event_id, first received wins. Rebuilding (rather than
appending) is what lets a duplicate arriving a day late land
in exactly one place. This step runs before every
aggregation; it is the pipeline's guarantee that no event is
ever counted twice.

```sql
DELETE FROM email_metrics.events_clean;

INSERT INTO email_metrics.events_clean
SELECT event_id, event_type, campaign_id, recipient_id,
       event_ts, CAST(event_ts AS DATE)
FROM (
  SELECT *, ROW_NUMBER() OVER (
    PARTITION BY event_id
    ORDER BY arrival_day, event_ts
  ) AS rn
  FROM email_metrics.events_raw
)
WHERE rn = 1;
```

**Check**: `SELECT COUNT(*) FROM email_metrics.events_clean;`
gives **7,856**: the 7,946 arrived rows minus the 90
duplicates the simulator planted.

### Step 3: Denormalize

Join each clean event to its campaign, so every reader gets
the campaign name, channel and send date on the row and
nobody repeats the join. A left join, deliberately: an event
whose campaign is missing from the reference data keeps its
row with empty attributes, visible in the metrics as an
unknown campaign, instead of vanishing.

```sql
DELETE FROM email_metrics.events_denormalized;

INSERT INTO email_metrics.events_denormalized
SELECT e.event_id, e.event_type, e.campaign_id, e.recipient_id,
       e.event_ts, c.campaign_name, c.channel, c.send_date,
       e.event_day
FROM email_metrics.events_clean e
LEFT JOIN email_metrics.campaigns c
  ON c.campaign_id = e.campaign_id;
```

**Check**: the denormalized table also has **7,856** rows,
and `SELECT COUNT(*) FROM email_metrics.events_denormalized WHERE campaign_name IS NULL;`
gives **0** with the sample data.

### Step 4: Build the day's metrics

One aggregation produces the whole published row: counts per
event type, distinct recipients for the unique counts, and
the two rates from the spec's definitions (unique opens over
sends, unique clicks over sends, rounded to 4 decimals). The
division is guarded twice, on purpose: `NULLIF` turns a zero
send count into a null instead of an error, and `COALESCE`
turns that null into the rate the aggregation spec defines
for a zero denominator, 0. Skipping the `COALESCE` is the
classic way this query quietly publishes nulls; the golden
evals pin the behaviour.

```sql
DELETE FROM email_metrics.campaign_metrics_daily
WHERE day = DATE '{day}';

INSERT INTO email_metrics.campaign_metrics_daily
SELECT campaign_id,
       CAST(event_ts AS DATE) AS day,
       COUNT_IF(event_type = 'sent') AS sends,
       COUNT_IF(event_type = 'open') AS opens,
       COUNT(DISTINCT CASE WHEN event_type = 'open'
              THEN recipient_id END) AS unique_opens,
       COUNT_IF(event_type = 'click') AS clicks,
       COUNT(DISTINCT CASE WHEN event_type = 'click'
              THEN recipient_id END) AS unique_clicks,
       COUNT_IF(event_type = 'bounce') AS bounces,
       COUNT_IF(event_type = 'unsubscribe') AS unsubscribes,
       COALESCE(ROUND(CAST(COUNT(DISTINCT CASE WHEN event_type = 'open'
              THEN recipient_id END) AS DOUBLE)
             / NULLIF(COUNT_IF(event_type = 'sent'), 0), 4), 0) AS open_rate,
       COALESCE(ROUND(CAST(COUNT(DISTINCT CASE WHEN event_type = 'click'
              THEN recipient_id END) AS DOUBLE)
             / NULLIF(COUNT_IF(event_type = 'sent'), 0), 4), 0) AS click_rate
FROM email_metrics.events_denormalized
WHERE CAST(event_ts AS DATE) = DATE '{day}'
GROUP BY campaign_id, CAST(event_ts AS DATE);
```

**Check**: after processing all 14 days the metrics table
has **28 rows**, one per campaign per day, and the last
day's first row reads: campaign C141, sends **150**, opens
**76**, unique opens **64**, clicks **15**, bounces **4**,
unsubscribes **1**, open rate **0.4267**, click rate **0.1**.
Note opens 76 against unique opens 64: twelve of those opens
were repeats by someone who had already opened.

### Step 5: Reconcile before publishing

The guard that makes the metrics trustworthy: for the day,
the sends in the metrics table must equal the sent events in
the clean table, campaign by campaign. If this query returns
a row, stop: do not publish, find the difference first.

```sql
SELECT m.campaign_id, m.sends AS metrics_sends,
       c.sends AS clean_sends
FROM (SELECT campaign_id, sends
      FROM email_metrics.campaign_metrics_daily
      WHERE day = DATE '{day}') m
FULL JOIN (SELECT campaign_id, COUNT(*) AS sends
           FROM email_metrics.events_clean
           WHERE event_type = 'sent'
             AND CAST(event_ts AS DATE) = DATE '{day}'
           GROUP BY campaign_id) c
  ON c.campaign_id = m.campaign_id
WHERE m.sends IS DISTINCT FROM c.sends;
```

**Check**: with the sample data this returns **no rows** for
every day, and across all 14 days the metrics sends sum to
**4,789**, exactly the sent events in the clean table.

## Part 5: Run it as a daily batch

The daily run is steps 1 to 5 in order, with the day as the
only parameter. In production each step is a Glue job running
the same SQL, chained by an EventBridge schedule; the jobs
run as the `email-metrics-processing` role from Part 1.
(Creating the jobs themselves is the natural next step after
this walkthrough; the SQL does not change.) Publishing is
the last act of the run: a QuickSight dataset on
`campaign_metrics_daily` through Athena, refreshed only
after Step 5's reconciliation check passes for the day.

Two operational facts worth learning here:

- **Reruns are boring, by design.** An open for Tuesday's
  campaign arrives Thursday: rerun steps 1 to 5 with `{day}`
  set to Tuesday. Because every step deletes before it
  inserts, the rerun replaces the day instead of doubling
  it. The spec allows events up to 3 days late; rerunning
  the last three days each morning is the simple way to
  honour that.
- **The local stand-in.** `simulate_daily_batch.py` in this
  folder runs the same logic without AWS: it plays the
  generated day folders in arrival order, deduplicates,
  denormalizes in memory, rebuilds the metrics, and checks
  reconciliation after every day. Use it to see the batch
  rhythm before wiring up Glue.

```bash
python3 simulate_daily_batch.py --data sample-data
```

## Part 6: Permissions

Three identities touch this system. Each gets the least it
needs:

| Who | Can do | Why |
|---|---|---|
| The engineer running Terraform | Create the bucket, the Glue database, and IAM roles and policies | One time setup (Part 1) |
| `email-metrics-processing` (the jobs) | Read and write the data bucket, read and write tables in `email_metrics`, write logs | Runs steps 1 to 5; it cannot read any other bucket or database |
| `email-metrics-analyst` (people querying) | Run Athena queries, read the catalogue, read the `results/` prefix, write only Athena's own output | Reporting reads the metrics table; raw events stay out of reach |

Two habits to keep: roles are scoped to this bucket and
database in `terraform/main.tf`, never `*` on S3; and nobody
queries as the processing role, because the role that can
rewrite history should never be the role that reads it.

## Part 7: Clean up

```bash
aws s3 rm s3://<your-bucket> --recursive
cd terraform && terraform destroy -var="bucket_name=email-metrics-example-<your-suffix>"
```

## What is verified, and what is not

The simulator and the batch simulator run, and their outputs
are the check numbers quoted above. The golden evals in the
pipeline's `evals/` folder pass against the same logic. The
Terraform passes `terraform fmt -check` and
`terraform validate` against the AWS provider (checked
2 Dec 2026, Terraform 1.9.8, AWS provider 5.100.0). The
Terraform and the Athena SQL in this walkthrough have **not
yet been applied in a real AWS account**; running Parts 1 to
5 end to end in one is the remaining step before this example
can be called production verified. One known gap carried
from the spec: bounces and
unsubscribes are counted on the day the event occurred, not
the campaign's send day, because the events carry no send
level key.
