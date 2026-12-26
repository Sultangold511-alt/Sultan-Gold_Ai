
import os
import requests

from datetime import datetime, timedelta, timezone

API_URL = "https://api.twelvedata.com/time_series"

INTERVALS = {
    "5min": timedelta(minutes=5),
    "15min": timedelta(minutes=15),
    "1h": timedelta(hours=1),
    "4h": timedelta(hours=4),
}


def get_gold_candles(interval="5min", outputsize=100):
    api_key = os.getenv("TWELVE_DATA_API_KEY")

    if not api_key:
        raise RuntimeError("Twelve Data API key is missing")

    if interval not in INTERVALS:
        raise ValueError("Unsupported interval")

    params = {
        "symbol": "XAU/USD",
        "interval": interval,
        "outputsize": outputsize,
        "apikey": api_key,
        "format": "JSON",
        "order": "DESC",
        "timezone": "UTC"
    }

    response = requests.get(
        API_URL,
        params=params,
        timeout=20
    )

    response.raise_for_status()
    data = response.json()

    if data.get("status") == "error":
        raise RuntimeError(
            data.get("message", "Data provider error")
        )

    values = data.get("values")

    if not isinstance(values, list) or not values:
        raise RuntimeError("No candle data received")

    try:
        values.sort(
            key=lambda candle: datetime.strptime(
                candle["datetime"],
                "%Y-%m-%d %H:%M:%S"
            ),
            reverse=True
        )
    except (KeyError, ValueError, TypeError):
        raise RuntimeError("Invalid candle datetime format")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    interval_duration = INTERVALS[interval]

    closed_candles = []

    for candle in values:
        try:
            candle_time = datetime.strptime(
                candle["datetime"],
                "%Y-%m-%d %H:%M:%S"
            )

            candle_close_time = candle_time + interval_duration

            if candle_close_time <= now:
                closed_candles.append(candle)

        except (KeyError, ValueError, TypeError):
            continue

    if not closed_candles:
        raise RuntimeError("No completed candles available")

    return closed_candles


def check_candle_data(interval="5min"):
    candles = get_gold_candles(
        interval=interval,
        outputsize=100
    )

    timestamps = [
        datetime.strptime(
            candle["datetime"],
            "%Y-%m-%d %H:%M:%S"
        )
        for candle in candles
    ]

    correct_order = all(
        timestamps[i] >= timestamps[i + 1]
        for i in range(len(timestamps) - 1)
    )

    return {
        "count": len(candles),
        "latest": candles[0]["datetime"],
        "oldest": candles[-1]["datetime"],
        "correct_order": correct_order
    }
