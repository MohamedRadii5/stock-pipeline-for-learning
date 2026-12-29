import csv
import io
import json

import boto3


BUCKET = "yahoo-finance-stock-pipeline-2026"
RAW_PREFIX = "raw/"
TRANSFORMED_PREFIX = "transformed/"

s3 = boto3.client("s3")

paginator = s3.get_paginator("list_objects_v2")
raw_objects = []
for page in paginator.paginate(Bucket=BUCKET, Prefix=RAW_PREFIX):
    raw_objects.extend(
        item
        for item in page.get("Contents", [])
        if item["Key"].startswith(RAW_PREFIX) and item["Key"] != RAW_PREFIX
    )

if not raw_objects:
    raise RuntimeError(f"No raw JSON files found in s3://{BUCKET}/{RAW_PREFIX}")

latest = max(raw_objects, key=lambda item: item["LastModified"])
raw_key = latest["Key"]

raw_response = s3.get_object(Bucket=BUCKET, Key=raw_key)
data = json.loads(raw_response["Body"].read().decode("utf-8"))

csv_buffer = io.StringIO(newline="")
fieldnames = ["symbol", "longName", "regularMarketPrice"]
writer = csv.DictWriter(csv_buffer, fieldnames=fieldnames)
writer.writeheader()

for stock in data["quoteResponse"]["result"]:
    writer.writerow({
        "symbol": stock["symbol"],
        "longName": stock.get("longName", ""),
        "regularMarketPrice": stock["regularMarketPrice"],
    })

source_name = raw_key.rsplit("/", 1)[-1]
csv_name = source_name.rsplit(".", 1)[0] + ".csv"
transformed_key = f"{TRANSFORMED_PREFIX}{csv_name}"

s3.put_object(
    Bucket=BUCKET,
    Key=transformed_key,
    Body=csv_buffer.getvalue().encode("utf-8"),
    ContentType="text/csv",
)

print(f"s3://{BUCKET}/{transformed_key}")
