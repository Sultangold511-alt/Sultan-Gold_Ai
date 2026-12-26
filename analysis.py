
import math


# =========================================================
# أدوات أساسية
# =========================================================

def _number(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("Invalid candle value")
    return result


def _ascending(candles):
    """تحويل الشموع من الأحدث إلى الأقدم إلى الترتيب الزمني."""
    return list(reversed(candles))


def _ema(values_desc, period):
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
        for c in _ascending(candles)
    ]

    changes = [
        closes[i] - closes[i - 1]
        for i in range(1, len(closes))
    ]

    gains = [max(x, 0) for x in changes]
    losses = [max(-x, 0) for x in changes]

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

    if avg_gain == 0:
        return 0.0

    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def _adx_atr(candles, period=14):
    if len(candles) < period * 2 + 2:
        return None

    data = _ascending(candles)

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

        up = high - previous_high
        down = previous_low - low

        trs.append(max(
            high - low,
            abs(high - previous_close),
            abs(low - previous_close),
        ))

        plus_dm.append(
            up if up > down and up > 0 else 0
        )

        minus_dm.append(
            down if down > up and down > 0 else 0
        )

    tr_sum = sum(trs[:period])
    plus_sum = sum(plus_dm[:period])
    minus_sum = sum(minus_dm[:period])

    dx_values = []

    def get_dx():
        if tr_sum <= 0:
            return 0.0

        plus_di = 100 * plus_sum / tr_sum
        minus_di = 100 * minus_sum / tr_sum
        total = plus_di + minus_di

        if total == 0:
            return 0.0

        return 100 * abs(plus_di - minus_di) / total

    dx_values.append(get_dx())

    for i in range(period, len(trs)):
        tr_sum = tr_sum - tr_sum / period + trs[i]

        plus_sum = (
            plus_sum - plus_sum / period + plus_dm[i]
        )

        minus_sum = (
            minus_sum - minus_sum / period + minus_dm[i]
        )

        dx_values.append(get_dx())

    if len(dx_values) < period:
        return None

    adx = sum(dx_values[:period]) / period

    for dx in dx_values[period:]:
        adx = (
            adx * (period - 1) + dx
        ) / period

    return {
        "adx": adx,
        "atr": tr_sum / period,
        "plus_di": 100 * plus_sum / tr_sum if tr_sum else 0,
        "minus_di": 100 * minus_sum / tr_sum if tr_sum else 0,
    }


# =========================================================
# بنية السوق: القمم والقيعان
# =========================================================

def _swing_points(candles, left=2, right=2):
    data = _ascending(candles)

    highs = []
    lows = []

    for i in range(left, len(data) - right):
        high = _number(data[i]["high"])
        low = _number(data[i]["low"])

        surrounding_highs = [
            _number(data[j]["high"])
            for j in range(i - left, i + right + 1)
            if j != i
        ]

        surrounding_lows = [
            _number(data[j]["low"])
            for j in range(i - left, i + right + 1)
            if j != i
        ]

        if high > max(surrounding_highs):
            highs.append({
                "index": i,
                "price": high,
            })

        if low < min(surrounding_lows):
            lows.append({
                "index": i,
                "price": low,
            })

    return highs, lows


def _market_structure(candles):
    highs, lows = _swing_points(candles)

    if len(highs) < 2 or len(lows) < 2:
        return {
            "direction": "غير محدد",
            "bos_up": False,
            "bos_down": False,
            "highs": highs,
            "lows": lows,
        }

    higher_high = highs[-1]["price"] > highs[-2]["price"]
    higher_low = lows[-1]["price"] > lows[-2]["price"]

    lower_high = highs[-1]["price"] < highs[-2]["price"]
    lower_low = lows[-1]["price"] < lows[-2]["price"]

    if higher_high and higher_low:
        direction = "صاعد"
    elif lower_high and lower_low:
        direction = "هابط"
    else:
        direction = "مختلط"

    latest_close = _number(candles[0]["close"])

    return {
        "direction": direction,
        "bos_up": latest_close > highs[-1]["price"],
        "bos_down": latest_close < lows[-1]["price"],
        "highs": highs,
        "lows": lows,
    }


# =========================================================
# سحب السيولة المحتمل
# =========================================================

def _liquidity_sweep(candles, lookback=20, recent=5):
    if len(candles) < lookback + recent + 1:
        return {
            "sweep_high": False,
            "sweep_low": False,
        }

    sweep_high = False
    sweep_low = False

    for i in range(recent):
        candle = candles[i]
        previous = candles[i + 1:i + lookback + 1]

        if len(previous) < lookback:
            continue

        previous_high = max(
            _number(c["high"]) for c in previous
        )

        previous_low = min(
            _number(c["low"]) for c in previous
        )

        high = _number(candle["high"])
        low = _number(candle["low"])
        close = _number(candle["close"])

        if high > previous_high and close < previous_high:
            sweep_high = True

        if low < previous_low and close > previous_low:
            sweep_low = True

    return {
        "sweep_high": sweep_high,
        "sweep_low": sweep_low,
    }


# =========================================================
# مناطق العرض والطلب التقديرية
# =========================================================

def _find_supply_demand(candles):
    data = _ascending(candles)

    if len(data) < 30:
        return {
            "demand": None,
            "supply": None,
        }

    indicators = _adx_atr(candles)

    if not indicators or indicators["atr"] <= 0:
        return {
            "demand": None,
            "supply": None,
        }

    atr = indicators["atr"]

    demand = None
    supply = None

    start = max(0, len(data) - 30)

    for i in range(len(data) - 4, start - 1, -1):
        candle = data[i]

        open_price = _number(candle["open"])
        close = _number(candle["close"])

        if i + 3 >= len(data):
            continue

        future_close = _number(data[i + 3]["close"])
        displacement = future_close - close

        # شمعة هابطة تبعتها حركة صاعدة قوية
        if (
            demand is None
            and close < open_price
            and displacement >= atr * 0.8
        ):
            demand = {
                "low": _number(candle["low"]),
                "high": max(open_price, close),
            }

        # شمعة صاعدة تبعتها حركة هابطة قوية
        if (
            supply is None
            and close > open_price
            and displacement <= -atr * 0.8
        ):
            supply = {
                "low": min(open_price, close),
                "high": _number(candle["high"]),
            }

        if demand and supply:
            break

    return {
        "demand": demand,
        "supply": supply,
    }


def _near_zone(price, zone, atr, tolerance=0.35):
    if not zone or atr <= 0:
        return False

    return (
        zone["low"] - atr * tolerance
        <= price
        <= zone["high"] + atr * tolerance
    )


# =========================================================
# تحليل الاتجاه
# =========================================================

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
    structure = _market_structure(candles)

    if ema20 is None or ema50 is None or not indicators:
        return {
            "trend": "غير محدد",
            "strength": "تعذر حساب المؤشرات",
        }

    close = closes[0]
    adx = indicators["adx"]

    if ema20 > ema50 and close > ema20:
        trend = "صاعد"
    elif ema20 < ema50 and close < ema20:
        trend = "هابط"
    else:
        trend = "عرضي"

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
        "structure": structure["direction"],
    }


def compare_timeframes(h4_candles, h1_candles):
    h4 = analyze_trend(h4_candles)
    h1 = analyze_trend(h1_candles)

    if "غير محدد" in (h4["trend"], h1["trend"]):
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

    if (
        overall_trend == "صاعد"
        and close > _number(previous["high"])
        and close > open_price
    ):
        return {
            "confirmation": "تأكيد صعود",
            "strength": "اختراق شمعة سابقة",
            "signal": "مراقبة شراء",
        }

    if (
        overall_trend == "هابط"
        and close < _number(previous["low"])
        and close < open_price
    ):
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


# =========================================================
# نتيجة عدم وجود إشارة
# =========================================================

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


# =========================================================
# محرك التقييم الرئيسي
# =========================================================

def evaluate_signal(
    h4_candles,
    h1_candles,
    m15_candles,
    m5_candles,
):
    datasets = [
        h4_candles,
        h1_candles,
        m15_candles,
        m5_candles,
    ]

    if any(not data or len(data) < 60 for data in datasets):
        return _no_signal("بيانات غير كافية")

    try:
        h4 = analyze_trend(h4_candles)
        h1 = analyze_trend(h1_candles)

        direction = h4["trend"]

        if direction not in ("صاعد", "هابط"):
            return _no_signal("اتجاه H4 غير واضح")

        if h1["trend"] != direction:
            return _no_signal("اتجاه H4 وH1 غير متوافق")

        if h4["strength"] == "ضعيف أو عرضي":
            return _no_signal("قوة اتجاه H4 غير كافية")

        if h1["strength"] == "ضعيف أو عرضي":
            return _no_signal("قوة اتجاه H1 غير كافية")

        score = 0
        evidence = []

        # -------------------------------------------------
        # 1. توافق الاتجاه العام
        # -------------------------------------------------

        score += 2
        evidence.append("توافق اتجاه H4 وH1")

        if h4["adx"] >= 25 and h1["adx"] >= 25:
            score += 1
            evidence.append("قوة اتجاه جيدة")

        # -------------------------------------------------
        # 2. بنية السوق
        # -------------------------------------------------

        h4_structure = _market_structure(h4_candles)
        h1_structure = _market_structure(h1_candles)

        structure_count = 0

        for structure in (h4_structure, h1_structure):
            if structure["direction"] == direction:
                structure_count += 1

        if structure_count == 2:
            score += 2
            evidence.append("بنية السوق متوافقة")

        elif structure_count == 1:
            score += 1
            evidence.append("توافق جزئي في بنية السوق")

        # -------------------------------------------------
        # 3. تحليل M15
        # -------------------------------------------------

        m15_closes = [
            _number(c["close"]) for c in m15_candles
        ]

        m15_close = m15_closes[0]
        m15_ema = _ema(m15_closes, 20)
        m15_indicators = _adx_atr(m15_candles)
        m15_rsi = _rsi(m15_candles)

        if (
            m15_ema is None
            or not m15_indicators
            or m15_rsi is None
        ):
            return _no_signal("تعذر حساب مؤشرات M15")

        m15_atr = m15_indicators["atr"]

        if m15_atr <= 0:
            return _no_signal("تذبذب M15 غير صالح")

        zones = _find_supply_demand(m15_candles)

        if direction == "صاعد":
            if m15_close < m15_ema - m15_atr * 0.8:
                return _no_signal("تصحيح M15 أضعف من المطلوب")

            if not 42 <= m15_rsi <= 72:
                return _no_signal("زخم M15 غير مناسب للشراء")

            if _near_zone(
                m15_close,
                zones["demand"],
                m15_atr,
            ):
                score += 2
                evidence.append("السعر قريب من منطقة طلب")

            elif abs(m15_close - m15_ema) <= m15_atr * 0.8:
                score += 1
                evidence.append("السعر ضمن منطقة تصحيح")

        else:
            if m15_close > m15_ema + m15_atr * 0.8:
                return _no_signal("تصحيح M15 أضعف من المطلوب")

            if not 28 <= m15_rsi <= 58:
                return _no_signal("زخم M15 غير مناسب للبيع")

            if _near_zone(
                m15_close,
                zones["supply"],
                m15_atr,
            ):
                score += 2
                evidence.append("السعر قريب من منطقة عرض")

            elif abs(m15_close - m15_ema) <= m15_atr * 0.8:
                score += 1
                evidence.append("السعر ضمن منطقة تصحيح")

        # -------------------------------------------------
        # 4. سحب السيولة
        # -------------------------------------------------

        liquidity = _liquidity_sweep(m15_candles)

        if direction == "صاعد" and liquidity["sweep_low"]:
            score += 2
            evidence.append("رصد سحب سيولة أسفل القيعان")

        elif direction == "هابط" and liquidity["sweep_high"]:
            score += 2
            evidence.append("رصد سحب سيولة أعلى القمم")

        # -------------------------------------------------
        # 5. تأكيد M5
        # -------------------------------------------------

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

        if not m5_indicators or m5_indicators["atr"] <= 0:
            return _no_signal("تعذر حساب تذبذب M5")

        m5_atr = m5_indicators["atr"]

        if candle_range > m5_atr * 2.5:
            return _no_signal("شمعة M5 واسعة - احتمال مطاردة السعر")

        if body_ratio < 0.45:
            return _no_signal("قوة جسم شمعة الدخول غير كافية")

        close_position = (entry - low) / candle_range

        if direction == "صاعد":
            bullish = entry > open_price
            breakout = entry > previous_high
            good_close = close_position >= 0.65

            if not bullish or not good_close:
                return _no_signal("سلوك شمعة M5 لا يؤكد الشراء")

        else:
            bearish = entry < open_price
            breakout = entry < previous_low
            good_close = close_position <= 0.35

            if not bearish or not good_close:
                return _no_signal("سلوك شمعة M5 لا يؤكد البيع")

        if breakout:
            score += 2
            evidence.append("اختراق بنية الشمعة السابقة")
        else:
            score += 1
            evidence.append("إغلاق قوي باتجاه الصفقة")

        if body_ratio >= 0.65:
            score += 1
            evidence.append("قوة جسم شمعة جيدة")

        # -------------------------------------------------
        # 6. وقف الخسارة الهيكلي
        # -------------------------------------------------

        if direction == "صاعد":
            swing_lows = _swing_points(m15_candles)[1]

            if swing_lows:
                recent_low = swing_lows[-1]["price"]
            else:
                recent_low = min(
                    _number(c["low"])
                    for c in m15_candles[:8]
                )

            stop = recent_low - m15_atr * 0.15
            risk = entry - stop
            trade_direction = "شراء"

        else:
            swing_highs = _swing_points(m15_candles)[0]

            if swing_highs:
                recent_high = swing_highs[-1]["price"]
            else:
                recent_high = max(
                    _number(c["high"])
                    for c in m15_candles[:8]
                )

            stop = recent_high + m15_atr * 0.15
            risk = stop - entry
            trade_direction = "بيع"

        if risk <= 0:
            return _no_signal("وقف الخسارة غير صالح")

        if risk < m15_atr * 0.25:
            return _no_signal("وقف الخسارة قريب جداً من الدخول")

        if risk > m15_atr * 2.5:
            return _no_signal("وقف الخسارة واسع جداً")

        # -------------------------------------------------
        # 7. تقييم جودة الفرصة
        # -------------------------------------------------

        # لا نسمح بإشارة A أو A+ دون تأكيد بنية السوق
        if structure_count == 0:
            return _no_signal("بنية السوق لا تؤكد الاتجاه")

        if score < 7:
            return _no_signal(
                f"الأدلة غير كافية - نقاط التقييم: {score}"
            )

        if direction == "صاعد":
            target_1 = entry + risk * 1.5
            target_2 = entry + risk * 2.5
        else:
            target_1 = entry - risk * 1.5
            target_2 = entry - risk * 2.5

        # A+ يتطلب توافقاً أقوى من مجرد مجموع النقاط
        strong_structure = structure_count == 2
        strong_trend = h4["adx"] >= 25 and h1["adx"] >= 25
        strong_entry = body_ratio >= 0.65 and breakout

        if (
            score >= 10
            and strong_structure
            and strong_trend
            and strong_entry
        ):
            grade = "A+"
        else:
            grade = "A"

        return {
            "valid": True,
            "grade": grade,
            "direction": trade_direction,
            "entry": round(entry, 5),
            "stop_loss": round(stop, 5),
            "target_1": round(target_1, 5),
            "target_2": round(target_2, 5),
            "risk_reward_1": 1.5,
            "reason": "، ".join(evidence),
            "indicators": {
                "h4_adx": round(h4["adx"], 2),
                "h1_adx": round(h1["adx"], 2),
                "m15_rsi": round(m15_rsi, 2),
                "m5_body_ratio": round(body_ratio, 2),
                "score": score,
                "structure": structure_count,
                "liquidity_sweep": (
                    liquidity["sweep_low"]
                    if direction == "صاعد"
                    else liquidity["sweep_high"]
                ),
            },
        }

    except (ValueError, KeyError, TypeError, IndexError) as exc:
        return _no_signal(
            f"تعذر إكمال التحليل بسبب مشكلة في البيانات: {str(exc)[:100]}"
        )
