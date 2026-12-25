
def analyze_trend(candles):
    """
    تحليل الاتجاه باستخدام الشموع الأخيرة.
    """

    if not candles or len(candles) < 30:
        return {
            "trend": "غير محدد",
            "strength": "بيانات غير كافية"
        }

    closes = [float(candle["close"]) for candle in candles]

    short_average = sum(closes[:10]) / 10
    long_average = sum(closes[:30]) / 30

    if short_average > long_average:
        trend = "صاعد"
    elif short_average < long_average:
        trend = "هابط"
    else:
        trend = "عرضي"

    difference = abs(short_average - long_average)
    strength = (
        "قوي نسبياً"
        if difference / long_average > 0.001
        else "ضعيف أو متردد"
    )

    return {
        "trend": trend,
        "strength": strength,
        "short_average": round(short_average, 3),
        "long_average": round(long_average, 3)
    }
