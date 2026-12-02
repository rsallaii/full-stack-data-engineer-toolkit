# Email metrics on AWS: the infrastructure.
#
# Deliberately one file and no modules, so a reader can follow
# every resource top to bottom. It creates exactly what the
# walkthrough needs:
#
#   - one S3 bucket (landing, raw, clean, results prefixes)
#   - one Glue database (the tables are created in Athena, in
#     Part 3 of the walkthrough, so their DDL stays readable)
#   - one IAM role for the processing jobs, scoped to this
#     bucket and this database
#   - one IAM role for analysts, read only
#
# Usage:
#   terraform init
#   terraform apply -var="bucket_name=email-metrics-example-<your-suffix>"

terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

variable "aws_region" {
  type    = string
  default = "us-west-2"
}

variable "bucket_name" {
  type        = string
  description = "Globally unique name for the data bucket."
}

variable "database_name" {
  type    = string
  default = "email_metrics"
}

provider "aws" {
  region = var.aws_region
}

# --- Storage -------------------------------------------------

resource "aws_s3_bucket" "data" {
  bucket = var.bucket_name
}

resource "aws_s3_bucket_public_access_block" "data" {
  bucket                  = aws_s3_bucket.data.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# The prefixes the pipeline uses. S3 has no real folders; these
# zero-byte objects just make the layout visible in the console.
#   landing/  the day batches, exactly as the simulator wrote them
#   raw/      Iceberg raw table
#   clean/    Iceberg clean and denormalized tables
#   results/  campaign metrics, Athena output
resource "aws_s3_object" "prefixes" {
  for_each = toset(["landing/", "raw/", "clean/", "results/", "athena-results/"])
  bucket   = aws_s3_bucket.data.id
  key      = each.value
}

# --- Catalogue -----------------------------------------------

resource "aws_glue_catalog_database" "email_metrics" {
  name = var.database_name
}

# --- Processing role -----------------------------------------
# Assumed by the Glue jobs (and by Athena when it writes).
# It can read and write this bucket and this database, and
# nothing else.

resource "aws_iam_role" "processing" {
  name = "email-metrics-processing"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "glue.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "processing" {
  name = "email-metrics-processing"
  role = aws_iam_role.processing.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "DataBucket"
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket"]
        Resource = [aws_s3_bucket.data.arn, "${aws_s3_bucket.data.arn}/*"]
      },
      {
        Sid    = "Catalogue"
        Effect = "Allow"
        Action = [
          "glue:GetDatabase", "glue:GetTable", "glue:GetTables",
          "glue:CreateTable", "glue:UpdateTable", "glue:GetPartitions"
        ]
        Resource = "*"
      },
      {
        Sid      = "Logs"
        Effect   = "Allow"
        Action   = ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = "*"
      }
    ]
  })
}

# --- Analyst role --------------------------------------------
# Read only: query the catalogue with Athena, read the results
# prefix, write nothing but Athena's own query output.

resource "aws_iam_role" "analyst" {
  name = "email-metrics-analyst"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { AWS = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:root" }
      Action    = "sts:AssumeRole"
    }]
  })
}

data "aws_caller_identity" "current" {}

resource "aws_iam_role_policy" "analyst" {
  name = "email-metrics-analyst"
  role = aws_iam_role.analyst.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ReadResults"
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:ListBucket"]
        Resource = [aws_s3_bucket.data.arn, "${aws_s3_bucket.data.arn}/results/*"]
      },
      {
        Sid      = "AthenaOutput"
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:PutObject"]
        Resource = "${aws_s3_bucket.data.arn}/athena-results/*"
      },
      {
        Sid    = "Query"
        Effect = "Allow"
        Action = [
          "athena:StartQueryExecution", "athena:GetQueryExecution",
          "athena:GetQueryResults", "athena:StopQueryExecution",
          "glue:GetDatabase", "glue:GetTable", "glue:GetTables"
        ]
        Resource = "*"
      }
    ]
  })
}

# --- Outputs ---------------------------------------------------

output "bucket_name" {
  value = aws_s3_bucket.data.id
}

output "database_name" {
  value = aws_glue_catalog_database.email_metrics.name
}

output "processing_role_arn" {
  value = aws_iam_role.processing.arn
}

output "analyst_role_arn" {
  value = aws_iam_role.analyst.arn
}
