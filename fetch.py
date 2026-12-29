import json
from datetime import datetime, timezone
from pathlib import Path

import boto3
import requests

URL = "https://yfapi.net/v6/finance/quote"
SYMBOLS = "AAPL,MSFT,GOOGL,AMZN"

secrets = boto3.client("secretsmanager", region_name="eu-north-1")
secret = secrets.get_secret_value(SecretId="stock-pipeline/yf-api-key")
secret_data = json.loads(secret["SecretString"])
api_key = secret_data["YF_API_KEY"]

response = requests.get(
    URL,
    headers={"X-API-KEY": api_key},
    params={"symbols": SYMBOLS},
    timeout=30,
)
response.raise_for_status()

data = response.json()
timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
path = Path("data/raw") / f"stocks_{timestamp}.json"
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(data, indent=2), encoding="utf-8")

print(f"Saved to {path}")

for stock in data["quoteResponse"]["result"]:
    print(f"{stock['symbol']}: {stock['regularMarketPrice']}")

s3 = boto3.client("s3")
s3.upload_file(str(path), "yahoo-finance-stock-pipeline-2026", f"raw/{path.name}")
print(f"s3://yahoo-finance-stock-pipeline-2026/raw/{path.name}")