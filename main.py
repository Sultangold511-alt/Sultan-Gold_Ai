
import os
import logging

from datetime import datetime, timezone

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
)

from market_data import (
    get_gold_candles,
    check_candle_data,
    check_candle_freshness,
)

from market_session import get_market_session

from analysis import (
    analyze_trend,
    compare_timeframes,
    calculate_support_resistance,
    confirm_entry_m5,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET")
RENDER_URL = os.getenv("RENDER_EXTERNAL_URL")

TIMEFRAMES = {
    "H4": "4h",
    "H1": "1h",
    "M15": "15min",
    "M5": "5min",
}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👑 أهلاً بك في سلطان الذهب AI\n\n"
        "نظام تحليل الذهب XAU/USD\n"
        "محرك التحليل قيد التطوير.\n\n"
        "SULTAN GOLD AI"
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🟢 البوت يعمل.")


async def market_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        state, message = get_market_session()
        icon = "🔴" if state == "closed" else "🟡"
        now = datetime.now(timezone.utc)

        await update.message.reply_text(
            "👑 سلطان الذهب AI\n\n"
            "🌍 فحص حالة سوق الذهب\n\n"
            "الرمز: XAU/USD\n"
            f"الحالة: {icon} {message}\n"
            f"وقت الفحص: {now:%Y-%m-%d %H:%M:%S} UTC\n\n"
            "ℹ️ الفحص يعتمد على الجدول الأسبوعي المعتاد.\n"
            "العطلات الرسمية وحالة الوسيط لم تُتحقق بعد."
        )

    except Exception:
        logger.exception("Market session check failed")
        await update.message.reply_text(
            "⚠️ تعذر فحص حالة السوق."
        )


async def price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        candles = get_gold_candles("5min", 2)
        latest = candles[0]

        await update.message.reply_text(
            "🟡 بيانات الذهب من Twelve Data\n\n"
            f"آخر إغلاق متاح: {latest['close']}\n"
            f"وقت آخر شمعة: {latest['datetime']} UTC\n\n"
            "هذه بيانات سعرية وليست إشارة تداول."
        )

    except Exception:
        logger.exception("Gold price request failed")
        await update.message.reply_text(
            "⚠️ تعذر جلب بيانات الذهب حالياً."
        )


async def data_check(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        checked_at = datetime.now(timezone.utc)

        message = (
            "🔍 فحص بيانات سلطان الذهب AI\n\n"
            f"وقت الفحص: {checked_at:%Y-%m-%d %H:%M:%S} UTC\n\n"
        )

        for name, interval in TIMEFRAMES.items():
            candles = get_gold_candles(interval, 100)
            result = check_candle_data(interval)
            freshness = check_candle_freshness(candles, interval)

            order_status = (
                "🟢 صحيح"
                if result["correct_order"]
                else "🔴 غير صحيح"
            )

            fresh_status = (
                "🟢 حديثة"
                if freshness["fresh"]
                else "🔴 تحتاج فحص"
            )

            age = freshness["age_minutes"]
            age_text = (
                f"{age} دقيقة"
                if age is not None
                else "غير متاح"
            )

            message += (
                f"📊 {name}\n"
                f"عدد الشموع: {result['count']}\n"
                f"أحدث شمعة: {result['latest']} UTC\n"
                f"عمر البيانات: {age_text}\n"
                f"الحداثة: {fresh_status}\n"
                f"الترتيب: {order_status}\n"
                f"التفصيل: {freshness['message']}\n\n"
            )

        message += (
            "ℹ️ حدود الحداثة الحالية أولية وتحتاج اختباراً "
            "أثناء ساعات التداول."
        )

        await update.message.reply_text(message)

    except Exception:
        logger.exception("Candle data check failed")
        await update.message.reply_text(
            "⚠️ تعذر فحص بيانات الشموع حالياً."
        )


async def analyze(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        # أولاً: التحقق من حالة السوق
        state, session_message = get_market_session()

        if state == "closed":
            await update.message.reply_text(
                "👑 سلطان الذهب AI\n\n"
                "🔴 السوق مغلق\n\n"
                f"السبب: {session_message}\n\n"
                "تم إيقاف التحليل مؤقتاً.\n"
                "⚠️ لا توجد إشارة تداول."
            )
            return

        # ثانياً: جلب بيانات الفريمات الأربعة
        candles_by_name = {}

        for name, interval in TIMEFRAMES.items():
            candles_by_name[name] = get_gold_candles(
                interval=interval,
                outputsize=100
            )

        # ثالثاً: التحقق من حداثة كل فريم
        freshness_results = {}

        for name, interval in TIMEFRAMES.items():
            freshness_results[name] = check_candle_freshness(
                candles_by_name[name],
                interval
            )

        stale_timeframes = [
            name
            for name, result in freshness_results.items()
            if not result["fresh"]
        ]

        if stale_timeframes:
            details = "\n".join(
                f"• {name}: {freshness_results[name]['message']} "
                f"({freshness_results[name]['age_minutes']} دقيقة)"
                for name in stale_timeframes
            )

            await update.message.reply_text(
                "👑 سلطان الذهب AI\n\n"
                "⚠️ تم إيقاف التحليل\n\n"
                "بعض بيانات السوق قديمة أو غير صالحة:\n"
                f"{details}\n\n"
                "لن يصدر البوت أي إشارة حتى يتم التحقق "
                "من حداثة البيانات."
            )
            return

        # رابعاً: بدء التحليل بعد اجتياز الفحص
        h4_candles = candles_by_name["H4"]
        h1_candles = candles_by_name["H1"]
        m15_candles = candles_by_name["M15"]
        m5_candles = candles_by_name["M5"]

        result = compare_timeframes(h4_candles, h1_candles)
        zones = calculate_support_resistance(m15_candles)

        h4_trend = analyze_trend(h4_candles)
        h1_trend = analyze_trend(h1_candles)

        entry = confirm_entry_m5(
            m5_candles,
            result["direction"]
        )

        if (
            h4_trend["strength"] == "قوي نسبياً"
            and h1_trend["strength"] == "قوي نسبياً"
            and result["direction"] in ["صاعد", "هابط"]
        ):
            overall_strength = "قوي نسبياً"

        elif (
            h4_trend["strength"] in ["قوي نسبياً", "متوسط"]
            and h1_trend["strength"] in ["قوي نسبياً", "متوسط"]
            and result["direction"] in ["صاعد", "هابط"]
        ):
            overall_strength = "متوسط"

        else:
            overall_strength = "ضعيف أو متردد"

        message = (
            "👑 سلطان الذهب AI\n\n"
            "📊 تحليل الذهب متعدد الفريمات\n\n"
            f"اتجاه H4: {h4_trend['trend']}\n"
            f"قوة H4: {h4_trend['strength']}\n\n"
            f"اتجاه H1: {h1_trend['trend']}\n"
            f"قوة H1: {h1_trend['strength']}\n\n"
            f"الاتجاه العام: {result['direction']}\n"
            f"حالة الاتجاه: {result['message']}\n"
            f"قوة الاتجاه العامة: {overall_strength}\n\n"
            "📍 مناطق M15\n"
            f"الدعم: {zones['support']}\n"
            f"المقاومة: {zones['resistance']}\n\n"
            "🎯 تأكيد الدخول M5\n"
            f"التأكيد: {entry['confirmation']}\n"
            f"قوة التأكيد: {entry['strength']}\n"
            f"الحالة: {entry['signal']}\n\n"
            "⚠️ هذا تحليل فني تجريبي وليس نصيحة مالية. "
            "لا توجد إشارة تداول معتمدة."
        )

        await update.message.reply_text(message)

    except Exception:
        logger.exception("Multi-timeframe analysis failed")
        await update.message.reply_text(
            "⚠️ تعذر تحليل الذهب حالياً."
        )


def main():
    if not TOKEN or not WEBHOOK_SECRET or not RENDER_URL:
        raise RuntimeError("Missing required environment variables")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("price", price))
    app.add_handler(CommandHandler("analyze", analyze))
    app.add_handler(CommandHandler("data_check", data_check))
    app.add_handler(CommandHandler("market_status", market_status))

    app.run_webhook(
        listen="0.0.0.0",
        port=int(os.environ.get("PORT", 10000)),
        url_path=WEBHOOK_SECRET,
        webhook_url=f"{RENDER_URL}/{WEBHOOK_SECRET}",
        secret_token=WEBHOOK_SECRET,
        drop_pending_updates=True,
    )


if __name__ == "__main__":
    main()
