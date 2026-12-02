# Mapping: AWS

Status: draft

What each universal term is on AWS. Rows are added when a real
spec first uses the term. A term with no row is a gap: the
implement-spec skill stops and reports it instead of guessing.

| Universal term | On AWS | Notes |
|---|---|---|
| Event stream | Amazon Kinesis Data Streams | Ordering holds per partition key; use the pipeline's ordering key (for email events, recipient or campaign) |
| Raw storage | Amazon S3, objects grouped by arrival date | Append-only in practice: no update operations on landed objects |
| Raw table | Apache Iceberg table on S3, registered in the AWS Glue Data Catalog, partitioned by arrival date | Iceberg gives reruns and partition level replacement a table semantic instead of file management |
| Partitioned table storage | Iceberg tables on S3 with Glue Data Catalog | Same pattern as the raw table, used for denormalized and metrics tables |
| Transform job | AWS Glue (Spark) jobs | Validation, deduplication, denormalization and aggregation all run as Glue jobs in slice 1 |
| Schedule | Amazon EventBridge Scheduler starting the job chain | Daily rebuild plus on demand reruns for late events |
| Service identity | One IAM role per job | The role is the writer identity the table access rules name |
| Access rule | AWS Lake Formation grants on the catalog tables, plus IAM policies on roles | People read through team roles; jobs write through their service role |
| Publish to reporting | Metrics table queried by Amazon QuickSight through Amazon Athena | A pointer, not a copy: reporting reads the same Iceberg table |

## Gaps recorded

- Eval execution environment: slice 1 verifies eval semantics
  with a reference run (see the pipeline's examples snapshot).
  Running evals natively on AWS (Athena queries against fixture
  tables) is the next step and will be recorded here when done.
