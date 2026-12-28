import json
import os
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

URL = "https://yfapi.net/v6/finance/quote"
SYMBOLS = "AAPL,MSFT,GOOGL,AMZN"

response = requests.get(
    URL,
    headers={"X-API-KEY": os.environ["YF_API_KEY"]},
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