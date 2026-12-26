
def _number(value):
    return float(value)


def _ema(values_desc, period):
    """EMA للبيانات المرتبة من الأحدث إلى الأقدم."""
    if len(values_desc) < period:
        return None

    values = list(reversed([_number(v) for v in values_desc]))

    result = sum(values[:period]) / period
    alpha = 2 / (period + 1)

    for value in values[period:]:
        result = alpha * value + (1 - alpha) * result

    return result


def _rsi(candles, period=14):
    if len(candles) < period + 1:
        return None

    closes = [
        _number(c["close"])
        for c in reversed(candles)
    ]

    changes = [
        closes[i] - closes[i - 1]
        for i in range(1, len(closes))
    ]

    gains = [max(change, 0) for change in changes]
    losses = [max(-change, 0) for change in changes]

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period

    for i in range(period, len(changes)):
        avg_gain = (
            avg_gain * (period - 1) + gains[i]
        ) / period

        avg_loss = (
            avg_loss * (period - 1) + losses[i]
        ) / period

    if avg_loss == 0:
        return 100.0

    rs = avg_gain / avg_loss

    return 100 - (100 / (1 + rs))


def _adx_atr(candles, period=14):
    """
    حساب ADX وATR باستخدام شموع مرتبة
    من الأحدث إلى الأقدم.
    """
    if len(candles) < (period * 2 + 2):
        return None

    data = list(reversed(candles))

    trs = []
    plus_dm = []
    minus_dm = []

    for i in range(1, len(data)):
        current = data[i]
        previous = data[i - 1]

        high = _number(current["high"])
        low = _number(current["low"])
        previous_high = _number(previous["high"])
        previous_low = _number(previous["low"])
        previous_close = _number(previous["close"])

        up_move = high - previous_high
        down_move = previous_low - low

        tr = max(
            high - low,
            abs(high - previous_close),
            abs(low - previous_close),
        )

        trs.append(tr)

        plus_dm.append(
            up_move if up_move > down_move and up_move > 0 else 0
        )

        minus_dm.append(
            down_move if down_move > up_move and down_move > 0 else 0
        )

    tr_sum = sum(trs[:period])
    plus_sum = sum(plus_dm[:period])
    minus_sum = sum(minus_dm[:period])

    dx_values = []

    def calculate_dx():
        if tr_sum <= 0:
            return 0.0

        plus_di = 100 * plus_sum / tr_sum
        minus_di = 100 * minus_sum / tr_sum

        total = plus_di + minus_di

        if total == 0:
            return 0.0

        return 100 * abs(plus_di - minus_di) / total

    dx_values.append(calculate_dx())

    for i in range(period, len(trs)):
        tr_sum = tr_sum - tr_sum / period + trs[i]

        plus_sum = (
            plus_sum - plus_sum / period + plus_dm[i]
        )

        minus_sum = (
            minus_sum - minus_sum / period + minus_dm[i]
        )

        dx_values.append(calculate_dx())

    if len(dx_values) < period:
        return None

    adx = sum(dx_values[:period]) / period

    for dx in dx_values[period:]:
        adx = (
            adx * (period - 1) + dx
        ) / period

    atr = tr_sum / period

    return {
        "adx": adx,
        "atr": atr,
        "plus_di": 100 * plus_sum / tr_sum if tr_sum else 0,
        "minus_di": 100 * minus_sum / tr_sum if tr_sum else 0,
    }


def analyze_trend(candles):
    if not candles or len(candles) < 60:
        return {
            "trend": "غير محدد",
            "strength": "بيانات غير كافية",
        }

    closes = [_number(c["close"]) for c in candles]

    ema20 = _ema(closes, 20)
    ema50 = _ema(closes, 50)
    indicators = _adx_atr(candles)

    if ema20 is None or ema50 is None or indicators is None:
        return {
            "trend": "غير محدد",
            "strength": "تعذر حساب المؤشرات",
        }

    latest_close = closes[0]

    if ema20 > ema50 and latest_close > ema20:
        trend = "صاعد"

    elif ema20 < ema50 and latest_close < ema20:
        trend = "هابط"

    else:
        trend = "عرضي"

    adx = indicators["adx"]

    if trend == "عرضي" or adx < 18:
        strength = "ضعيف أو عرضي"

    elif adx >= 25:
        strength = "قوي نسبياً"

    else:
        strength = "متوسط"

    return {
        "trend": trend,
        "strength": strength,
        "ema20": round(ema20, 5),
        "ema50": round(ema50, 5),
        "adx": round(adx, 2),
        "atr": round(indicators["atr"], 5),
    }


def compare_timeframes(h4_candles, h1_candles):
    h4 = analyze_trend(h4_candles)
    h1 = analyze_trend(h1_candles)

    if h4["trend"] == "غير محدد" or h1["trend"] == "غير محدد":
        return {
            "direction": "غير محدد",
            "message": "البيانات غير كافية",
        }

    if h4["trend"] == h1["trend"]:
        return {
            "direction": h4["trend"],
            "message": "الاتجاه متوافق بين H4 و H1",
        }

    return {
        "direction": "متعارض",
        "message": "اتجاهات الفريمات غير متوافقة",
    }


def calculate_support_resistance(candles):
    if not candles or len(candles) < 20:
        return {
            "support": None,
            "resistance": None,
            "status": "بيانات غير كافية",
        }

    recent = candles[:20]

    return {
        "support": round(
            min(_number(c["low"]) for c in recent), 5
        ),
        "resistance": round(
            max(_number(c["high"]) for c in recent), 5
        ),
        "status": "تم حساب المناطق الأولية",
    }


def confirm_entry_m5(candles, overall_trend):
    if not candles or len(candles) < 30:
        return {
            "confirmation": "غير متوفر",
            "strength": "بيانات غير كافية",
            "signal": "لا توجد إشارة",
        }

    latest = candles[0]
    previous = candles[1]

    close = _number(latest["close"])
    open_price = _number(latest["open"])

    if overall_trend == "صاعد" and close > _number(previous["high"]) and close > open_price:
        return {
            "confirmation": "تأكيد صعود",
            "strength": "اختراق شمعة سابقة",
            "signal": "مراقبة شراء",
        }

    if overall_trend == "هابط" and close < _number(previous["low"]) and close < open_price:
        return {
            "confirmation": "تأكيد هبوط",
            "strength": "كسر شمعة سابقة",
            "signal": "مراقبة بيع",
        }

    return {
        "confirmation": "غير متوافق",
        "strength": "ضعيف",
        "signal": "لا توجد إشارة دخول",
    }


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
        "reason": reason,
    }


def evaluate_signal(
    h4_candles,
    h1_candles,
    m15_candles,
    m5_candles,
):
    """
    محرك تجريبي لتقييم فرص الذهب والبيتكوين.
    يفترض أن الشموع مكتملة ومرتبة من الأحدث إلى الأقدم.
    """

    datasets = [
        h4_candles,
        h1_candles,
        m15_candles,
        m5_candles,
    ]

    if any(not data or len(data) < 60 for data in datasets):
        return _no_signal("بيانات غير كافية")

    h4 = analyze_trend(h4_candles)
    h1 = analyze_trend(h1_candles)

    direction = h4["trend"]

    if direction not in ("صاعد", "هابط"):
        return _no_signal("اتجاه H4 غير واضح")

    if h1["trend"] != direction:
        return _no_signal("اتجاه H4 و H1 غير متوافق")

    if h4["strength"] == "ضعيف أو عرضي":
        return _no_signal("قوة اتجاه H4 غير كافية")

    if h1["strength"] == "ضعيف أو عرضي":
        return _no_signal("قوة اتجاه H1 غير كافية")

    # فحص M15
    m15_closes = [
        _number(c["close"]) for c in m15_candles
    ]

    m15_ema = _ema(m15_closes, 20)
    m15_indicators = _adx_atr(m15_candles)
    m15_rsi = _rsi(m15_candles)

    if (
        m15_ema is None
        or m15_indicators is None
        or m15_rsi is None
    ):
        return _no_signal("تعذر حساب مؤشرات M15")

    m15_atr = m15_indicators["atr"]
    m15_close = m15_closes[0]

    if m15_atr <= 0:
        return _no_signal("تذبذب M15 غير صالح")

    distance = abs(m15_close - m15_ema)

    if distance > m15_atr * 0.8:
        return _no_signal("السعر بعيد عن منطقة التصحيح")

    if direction == "صاعد":
        if m15_close < m15_ema - m15_atr * 0.45:
            return _no_signal("تصحيح M15 لا يدعم الشراء")

        if not 48 <= m15_rsi <= 68:
            return _no_signal("زخم RSI غير مناسب للشراء")

    else:
        if m15_close > m15_ema + m15_atr * 0.45:
            return _no_signal("تصحيح M15 لا يدعم البيع")

        if not 32 <= m15_rsi <= 52:
            return _no_signal("زخم RSI غير مناسب للبيع")

    # تأكيد M5
    latest = m5_candles[0]
    previous = m5_candles[1]

    entry = _number(latest["close"])
    open_price = _number(latest["open"])
    high = _number(latest["high"])
    low = _number(latest["low"])

    previous_high = _number(previous["high"])
    previous_low = _number(previous["low"])

    candle_range = high - low

    if candle_range <= 0:
        return _no_signal("شمعة M5 غير صالحة")

    body = abs(entry - open_price)
    body_ratio = body / candle_range

    m5_indicators = _adx_atr(m5_candles)

    if m5_indicators is None or m5_indicators["atr"] <= 0:
        return _no_signal("تعذر حساب تذبذب M5")

    m5_atr = m5_indicators["atr"]

    if candle_range > m5_atr * 2.2:
        return _no_signal("شمعة M5 واسعة جداً - احتمال مطاردة السعر")

    if body < m5_atr * 0.25:
        return _no_signal("قوة جسم شمعة الدخول غير كافية")

    if body_ratio < 0.55:
        return _no_signal("شمعة الدخول ضعيفة")

    if direction == "صاعد":
        confirmed = (
            entry > open_price
            and entry > previous_high
        )

    else:
        confirmed = (
            entry < open_price
            and entry < previous_low
        )

    if not confirmed:
        return _no_signal("لا يوجد تأكيد اختراق على M5")

    # وقف الخسارة وفق البنية السعرية والتذبذب
    if direction == "صاعد":
        recent_low = min(
            _number(c["low"]) for c in m5_candles[:6]
        )

        stop = recent_low - m5_atr * 0.2
        risk = entry - stop

    else:
        recent_high = max(
            _number(c["high"]) for c in m5_candles[:6]
        )

        stop = recent_high + m5_atr * 0.2
        risk = stop - entry

    if risk <= 0:
        return _no_signal("وقف الخسارة غير صالح")

    if risk < m5_atr * 0.5:
        return _no_signal("وقف الخسارة قريب جداً")

    if risk > m5_atr * 2.5:
        return _no_signal("وقف الخسارة واسع جداً")

    # الأهداف
    if direction == "صاعد":
        target_1 = entry + risk * 1.5
        target_2 = entry + risk * 2.5
        trade_direction = "شراء"

    else:
        target_1 = entry - risk * 1.5
        target_2 = entry - risk * 2.5
        trade_direction = "بيع"

    # التصنيف
    strong_trend = (
        h4["adx"] >= 25
        and h1["adx"] >= 25
    )

    strong_candle = body_ratio >= 0.7

    grade = (
        "A+"
        if strong_trend and strong_candle
        else "A"
    )

    return {
        "valid": True,
        "grade": grade,
        "direction": trade_direction,
        "entry": round(entry, 5),
        "stop_loss": round(stop, 5),
        "target_1": round(target_1, 5),
        "target_2": round(target_2, 5),
        "risk_reward_1": 1.5,
        "reason": (
            "توافق H4 وH1، "
            "تأكيد RSI وADX، "
            "تصحيح M15، "
            "واختراق M5"
        ),
        "indicators": {
            "h4_adx": round(h4["adx"], 2),
            "h1_adx": round(h1["adx"], 2),
            "m15_rsi": round(m15_rsi, 2),
            "m5_body_ratio": round(body_ratio, 2),
        },
    }
