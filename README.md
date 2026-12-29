# Stock Data Pipeline

## Overview

This project retrieves stock quote data from Yahoo Finance, saves the raw JSON response to Amazon S3, converts the latest raw JSON object to CSV, and stores the result in Amazon S3.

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

The container should not contain AWS credentials or secrets. For a local run, store temporary AWS credentials in an environment file outside this project, for example in a user-level secrets directory. The file can contain these entries:

```dotenv
AWS_ACCESS_KEY_ID=<temporary-access-key-id>
AWS_SECRET_ACCESS_KEY=<temporary-secret-access-key>
AWS_SESSION_TOKEN=<temporary-session-token>
AWS_REGION=eu-north-1
AWS_DEFAULT_REGION=eu-north-1
```

Do not commit this file or place it inside the repository.

### Build Locally

```bash
docker build -t stock-pipeline .
```

Pass the external file to Docker with `--env-file`, for example:

```bash
docker run --rm --env-file C:\Users\<user>\secrets\stock-pipeline.env stock-pipeline
```

The container should not contain the `.env` file, `.venv` directory, or local `data/` directory. AWS Batch also uses `eu-north-1` as the boto3 region.

### Push to Amazon ECR

```bash
aws ecr get-login-password --region eu-north-1 |
  docker login --username AWS --password-stdin <ecr-registry-uri>

docker tag stock-pipeline:latest <ecr-registry-uri>/<repository>:latest
docker push <ecr-registry-uri>/<repository>:latest
```

The ECR registry URI and repository name depend on the AWS environment.

### AWS Batch

Configure an AWS Batch compute environment with Fargate, a job queue, and a job definition that uses the ECR image.

AWS ECS and AWS Batch use two separate IAM roles:

- **Execution role:** assumed by ECS on behalf of the task. It allows ECS to pull the image from ECR and write container logs to CloudWatch Logs.
- **Job role:** assumed by the running container. Its permissions allow the Python application to read `stock-pipeline/yf-api-key` from AWS Secrets Manager and read, list, and write objects in the project S3 bucket.

The job role should trust `ecs-tasks.amazonaws.com`, and its permissions should be limited to the exact secret and bucket resources used by the job. For example, the application needs `secretsmanager:GetSecretValue`, `s3:ListBucket`, `s3:GetObject`, and `s3:PutObject`.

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
- Fixed an ECS job failure caused by ECS being unable to assume the job role. The role trust policy did not allow `ecs-tasks.amazonaws.com`, and the role also had no permissions policy. Updated the trust policy for ECS tasks and added a least-privilege policy for the required secret and S3 operations.

## Next Steps

- Add scheduling when this pipeline is ready to run periodically.
- Add job-level retry configuration and dead-letter handling.
- Add structured logging and CloudWatch log analysis.
- Add data validation and tests for the API response and CSV output.

## Proof of Run

### Batch jobs

![AWS Batch jobs](images/Jobs.png)

### Job status

![AWS Batch job status](images/job-status.png)

### S3 buckets

![Amazon S3 buckets](images/S3.png)

### Raw JSON objects

![Raw JSON objects in S3](images/S3-raw.png)

### Transformed CSV objects

![Transformed CSV objects in S3](images/S3-transformed.png)
