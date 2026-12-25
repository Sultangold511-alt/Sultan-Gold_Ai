
def analyze_trend(candles):
    """
    تحليل الاتجاه وقوته باستخدام المتوسطات
    وحركة السعر وتوافق الشموع.
    يفترض أن الشموع مرتبة من الأحدث إلى الأقدم.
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
    gap_percent = difference / long_average

    # قياس حركة السعر خلال آخر 10 شموع
    movement = (closes[0] - closes[9]) / closes[9]

    # قياس توافق حركة الشموع مع الاتجاه
    aligned_candles = 0

    for i in range(9):
        if trend == "صاعد" and closes[i] > closes[i + 1]:
            aligned_candles += 1

        elif trend == "هابط" and closes[i] < closes[i + 1]:
            aligned_candles += 1

    if trend == "عرضي":
        strength = "ضعيف أو عرضي"

    elif trend == "صاعد" and movement <= 0:
        strength = "ضعيف أو متردد"

    elif trend == "هابط" and movement >= 0:
        strength = "ضعيف أو متردد"

    elif (
        gap_percent >= 0.001
        and abs(movement) >= 0.0005
        and aligned_candles >= 6
    ):
        strength = "قوي نسبياً"

    elif (
        gap_percent >= 0.0004
        and abs(movement) >= 0.0002
        and aligned_candles >= 5
    ):
        strength = "متوسط"

    else:
        strength = "ضعيف أو متردد"

    return {
        "trend": trend,
        "strength": strength,
        "short_average": round(short_average, 3),
        "long_average": round(long_average, 3),
        "gap_percent": round(gap_percent * 100, 4),
        "movement_percent": round(movement * 100, 4),
        "aligned_candles": aligned_candles
    }


def compare_timeframes(h4_candles, h1_candles):
    h4 = analyze_trend(h4_candles)
    h1 = analyze_trend(h1_candles)

    if h4["trend"] == "غير محدد" or h1["trend"] == "غير محدد":
        return {
            "direction": "غير محدد",
            "message": "البيانات غير كافية للتحليل"
        }

    if h4["trend"] == h1["trend"]:
        return {
            "direction": h4["trend"],
            "message": "الاتجاه متوافق بين H4 و H1"
        }

    return {
        "direction": "متعارض",
        "message": "يوجد اختلاف بين اتجاه H4 و H1"
    }


def calculate_support_resistance(candles):
    if not candles or len(candles) < 20:
        return {
            "support": None,
            "resistance": None,
            "status": "بيانات غير كافية"
        }

    recent_candles = candles[:20]

    lows = [float(candle["low"]) for candle in recent_candles]
    highs = [float(candle["high"]) for candle in recent_candles]

    support = min(lows)
    resistance = max(highs)

    return {
        "support": round(support, 3),
        "resistance": round(resistance, 3),
        "status": "تم حساب المناطق الأولية"
    }


def confirm_entry_m5(candles, overall_trend):
    if not candles or len(candles) < 30:
        return {
            "confirmation": "غير متوفر",
            "strength": "بيانات غير كافية",
            "signal": "لا توجد إشارة"
        }

    closes = [float(candle["close"]) for candle in candles]

    short_average = sum(closes[:10]) / 10
    long_average = sum(closes[:30]) / 30

    if overall_trend == "صاعد" and short_average > long_average:
        return {
            "confirmation": "متوافق مع الاتجاه الصاعد",
            "strength": "مبدئي",
            "signal": "مراقبة فرصة شراء فقط"
        }

    if overall_trend == "هابط" and short_average < long_average:
        return {
            "confirmation": "متوافق مع الاتجاه الهابط",
            "strength": "مبدئي",
            "signal": "مراقبة فرصة بيع فقط"
        }

    return {
        "confirmation": "غير متوافق",
        "strength": "ضعيف",
        "signal": "لا توجد إشارة دخول"
    }
