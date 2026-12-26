
def analyze_trend(candles):
    """تحليل الاتجاه باستخدام متوسطات الإغلاق."""
    if not candles or len(candles) < 30:
        return {
            "trend": "غير محدد",
            "strength": "بيانات غير كافية"
        }

    closes = [float(c["close"]) for c in candles]
    short_average = sum(closes[:10]) / 10
    long_average = sum(closes[:30]) / 30

    if short_average > long_average:
        trend = "صاعد"
    elif short_average < long_average:
        trend = "هابط"
    else:
        trend = "عرضي"

    gap_percent = abs(short_average - long_average) / long_average
    movement = (closes[0] - closes[9]) / closes[9]

    aligned = sum(
        1 for i in range(9)
        if (
            trend == "صاعد" and closes[i] > closes[i + 1]
        ) or (
            trend == "هابط" and closes[i] < closes[i + 1]
        )
    )

    if trend == "عرضي":
        strength = "ضعيف أو عرضي"
    elif (trend == "صاعد" and movement <= 0) or (
        trend == "هابط" and movement >= 0
    ):
        strength = "ضعيف أو متردد"
    elif gap_percent >= 0.001 and abs(movement) >= 0.0005 and aligned >= 6:
        strength = "قوي نسبياً"
    elif gap_percent >= 0.0004 and abs(movement) >= 0.0002 and aligned >= 5:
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
        "aligned_candles": aligned
    }


def compare_timeframes(h4_candles, h1_candles):
    h4 = analyze_trend(h4_candles)
    h1 = analyze_trend(h1_candles)

    if "غير محدد" in (h4["trend"], h1["trend"]):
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

    recent = candles[:20]
    support = min(float(c["low"]) for c in recent)
    resistance = max(float(c["high"]) for c in recent)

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

    closes = [float(c["close"]) for c in candles]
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


def _ema(values, period):
    if len(values) < period:
        return None

    alpha = 2 / (period + 1)
    result = sum(values[-period:]) / period

    for value in values[-period + 1:]:
        result = alpha * value + (1 - alpha) * result

    return result


def _atr(candles, period=14):
    if len(candles) < period + 1:
        return None

    ranges = []

    for i in range(period):
        current = candles[i]
        previous = candles[i + 1]

        high = float(current["high"])
        low = float(current["low"])
        previous_close = float(previous["close"])

        ranges.append(max(
            high - low,
            abs(high - previous_close),
            abs(low - previous_close)
        ))

    return sum(ranges) / len(ranges)


def _no_signal(reason):
    return {
        "valid": False,
        "grade": None,
        "direction": None,
        "entry": None,
        "stop_loss": None,
        "target_1": None,
        "target_2": None,
        "risk_reward_1": None,
        "reason": reason
    }


def evaluate_signal(h4_candles, h1_candles, m15_candles, m5_candles):
    """
    تقييم تجريبي متعدد الفريمات.
    يفترض أن الشموع مرتبة من الأحدث إلى الأقدم،
    وأن جميعها شموع مغلقة.
    """

    datasets = [
        h4_candles, h1_candles, m15_candles, m5_candles
    ]

    if any(not data or len(data) < 30 for data in datasets):
        return _no_signal("بيانات غير كافية")

    h4 = analyze_trend(h4_candles)
    h1 = analyze_trend(h1_candles)

    direction = h4["trend"]

    if direction not in ("صاعد", "هابط") or h1["trend"] != direction:
        return _no_signal("اتجاه H4 و H1 غير متوافق")

    if h4["strength"] not in ("قوي نسبياً", "متوسط"):
        return _no_signal("قوة اتجاه H4 غير كافية")

    if h1["strength"] not in ("قوي نسبياً", "متوسط"):
        return _no_signal("قوة اتجاه H1 غير كافية")

    m15_closes = [float(c["close"]) for c in m15_candles]
    m15_ema = _ema(m15_closes, 20)
    m15_atr = _atr(m15_candles)

    if m15_ema is None or m15_atr is None or m15_atr <= 0:
        return _no_signal("تعذر حساب منطقة التصحيح")

    latest_m15 = m15_candles[0]
    m15_close = float(latest_m15["close"])
    m15_low = float(latest_m15["low"])
    m15_high = float(latest_m15["high"])

    distance = abs(m15_close - m15_ema)

    if distance > m15_atr * 0.6:
        return _no_signal("السعر بعيد عن منطقة التصحيح")

    if direction == "صاعد":
        if m15_close < m15_ema - m15_atr * 0.2:
            return _no_signal("تصحيح M15 لا يدعم الشراء")
    else:
        if m15_close > m15_ema + m15_atr * 0.2:
            return _no_signal("تصحيح M15 لا يدعم البيع")

    latest = m5_candles[0]
    previous = m5_candles[1]

    entry = float(latest["close"])
    open_price = float(latest["open"])
    high = float(latest["high"])
    low = float(latest["low"])
    previous_high = float(previous["high"])
    previous_low = float(previous["low"])

    candle_range = high - low

    if candle_range <= 0:
        return _no_signal("شمعة M5 غير صالحة")

    body_ratio = abs(entry - open_price) / candle_range

    if direction == "صاعد":
        confirmed = (
            entry > open_price
            and entry > previous_high
            and body_ratio >= 0.5
        )
    else:
        confirmed = (
            entry < open_price
            and entry < previous_low
            and body_ratio >= 0.5
        )

    if not confirmed:
        return _no_signal("لا يوجد تأكيد دخول كافٍ على M5")

    m5_atr = _atr(m5_candles)

    if m5_atr is None or m5_atr <= 0:
        return _no_signal("تعذر حساب تذبذب M5")

    if direction == "صاعد":
        recent_low = min(float(c["low"]) for c in m5_candles[:6])
        stop = recent_low - m5_atr * 0.2
        risk = entry - stop
    else:
        recent_high = max(float(c["high"]) for c in m5_candles[:6])
        stop = recent_high + m5_atr * 0.2
        risk = stop - entry

    if risk <= 0 or risk < m5_atr * 0.5:
        return _no_signal("مسافة وقف الخسارة غير مناسبة")

    if risk > m5_atr * 3:
        return _no_signal("وقف الخسارة واسع جداً")

    target_1 = entry + risk * 1.5 if direction == "صاعد" else entry - risk * 1.5
    target_2 = entry + risk * 2.5 if direction == "صاعد" else entry - risk * 2.5

    strong_trend = (
        h4["strength"] == "قوي نسبياً"
        and h1["strength"] == "قوي نسبياً"
    )

    strong_confirmation = body_ratio >= 0.7

    grade = "A+" if strong_trend and strong_confirmation else "A"

    return {
        "valid": True,
        "grade": grade,
        "direction": "شراء" if direction == "صاعد" else "بيع",
        "entry": round(entry, 3),
        "stop_loss": round(stop, 3),
        "target_1": round(target_1, 3),
        "target_2": round(target_2, 3),
        "risk_reward_1": 1.5,
        "reason": (
            "توافق H4 وH1، تصحيح M15، وتأكيد اختراق M5"
        )
    }
