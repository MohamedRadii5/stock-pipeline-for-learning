# Stock Data Pipeline

## Overview

This project retrieves daily stock quote data from Yahoo Finance, saves the raw JSON response to Amazon S3, converts the latest raw JSON object to CSV, and stores the result in Amazon S3.

The Docker image contains two Python scripts:

1. `fetch.py` retrieves the API key from AWS Secrets Manager, requests quotes for configured symbols, saves a timestamped JSON file locally, uploads it to `raw/` in S3, and prints the stock prices.
2. `transform.py` finds the latest JSON object in `raw/`, extracts `symbol`, `longName`, and `regularMarketPrice`, and uploads a matching `.csv` file to `transformed/`.

The container runs `fetch.py` first and then `transform.py`. The `&&` startup command stops the container if `fetch.py` fails.

## Architecture

```mermaid
flowchart LR
    YF[Yahoo Finance API]
    SM[AWS Secrets Manager]
    ECR[Amazon ECR]
    Batch[AWS Batch with Fargate]
    S3[(Amazon S3)]
    EB[Amazon EventBridge]
    SNS[Amazon SNS]
    Email[Email subscriber]

    SM -->|YF API key| Batch
    YF -->|Quote JSON| Batch
    ECR -->|Container image| Batch
    Batch -->|Raw JSON| S3
    S3 -->|Latest raw JSON| Batch
    Batch -->|CSV| S3
    Batch -->|Failed job state| EB
    EB --> SNS
    SNS --> Email
```

## AWS Services

| Service | Purpose |
| --- | --- |
| Amazon ECR | Stores the Docker image for the pipeline. |
| AWS Batch | Runs the container as a managed batch job. |
| AWS Fargate | Provides serverless compute for the AWS Batch job without managing EC2 instances. |
| AWS Secrets Manager | Stores the Yahoo Finance API key outside source code and container images. |
| Amazon S3 | Stores raw JSON files under `raw/` and transformed CSV files under `transformed/`. |
| Amazon EventBridge | Detects AWS Batch job failure events and routes them to an alert target. |
| Amazon SNS | Sends the failure notification to an email subscriber. |

## How to Run

### Prerequisites

- Docker
- AWS credentials available to boto3
- Permission to read the `stock-pipeline/yf-api-key` secret
- Permission to read and write the `yahoo-finance-stock-pipeline-2026` S3 bucket
- The Docker image pushed to Amazon ECR

AWS credentials are supplied to boto3 through the normal AWS credential chain. Do not copy AWS credentials or secrets into the image.

### Build Locally

```bash
docker build -t stock-pipeline .
```

To run the container locally, provide AWS credentials through the environment or an AWS credentials profile. The container should not contain the `.env` file, `.venv` directory, or local `data/` directory.

```bash
docker run --rm stock-pipeline
```

AWS Batch runs the image with `eu-north-1` configured as the region for boto3.

### Push to Amazon ECR

```bash
aws ecr get-login-password --region eu-north-1 |
  docker login --username AWS --password-stdin <ecr-registry-uri>

docker tag stock-pipeline:latest <ecr-registry-uri>/<repository>:latest
docker push <ecr-registry-uri>/<repository>:latest
```

The ECR registry URI and repository name depend on the AWS environment.

### AWS Batch

Configure an AWS Batch compute environment with Fargate, a job queue, and a job definition that uses the ECR image. Attach an execution role or task role with the following access:

- `secretsmanager:GetSecretValue` for `stock-pipeline/yf-api-key`
- `s3:PutObject` and `s3:GetObject` access for the project bucket
- `s3:ListBucket` access for finding the latest raw object

Submit the job definition through the AWS console or AWS CLI to run the pipeline.

## S3 Layout

```text
yahoo-finance-stock-pipeline-2026/
  raw/
    stocks_<timestamp>.json
  transformed/
    stocks_<timestamp>.csv
```

The raw JSON filename and transformed CSV filename use the same timestamp and basename.

## CSV Columns

| Column | Source |
| --- | --- |
| `symbol` | Stock ticker symbol |
| `longName` | Full stock name |
| `regularMarketPrice` | Regular market price |

## Failure Notifications

If the AWS Batch job fails, EventBridge receives the Batch job state-change event. The EventBridge rule sends the event to SNS, and SNS emails subscribed recipients.

## Problems Solved

- Keeps API credentials out of `.env` files and source code.
- Builds a reproducible Python environment in a slim container.
- Separates raw and transformed data in S3.
- Removes the need to provide local JSON data by reading the latest raw object from S3.
- Avoids running the transform step when fetching fails.
- Provides automatic email notifications for AWS Batch failures.

## Next Steps

- Add an EventBridge schedule or AWS Batch job parameter to run the pipeline periodically.
- Add job-level retry configuration and dead-letter handling.
- Add structured logging and CloudWatch log analysis.
- Add data validation and tests for the API response and CSV output.
