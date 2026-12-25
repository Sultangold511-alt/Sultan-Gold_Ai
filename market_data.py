
import os
import requests

API_URL = "https://api.twelvedata.com/time_series"

def get_gold_candles(interval="5min", outputsize=100):
    api_key = os.getenv("TWELVE_DATA_API_KEY")

    if not api_key:
        raise RuntimeError("Twelve Data API key is missing")

    params = {
        "symbol": "XAU/USD",
        "interval": interval,
        "outputsize": outputsize,
        "apikey": api_key,
        "format": "JSON"
    }

    response = requests.get(
        API_URL,
        params=params,
        timeout=20
    )
    response.raise_for_status()

    data = response.json()

    if data.get("status") == "error":
        raise RuntimeError(data.get("message", "Data provider error"))

    if "values" not in data:
        raise RuntimeError("No candle data received")

    return data["values"]
