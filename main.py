
import os
import logging

from datetime import datetime, timezone, timedelta

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
)

from market_data import get_gold_candles, check_candle_data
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

TIMEFRAME_DURATIONS = {
    "H4": timedelta(hours=4),
    "H1": timedelta(hours=1),
    "M15": timedelta(minutes=15),
    "M5": timedelta(minutes=5),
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
        timeframes = {
            "H4": "4h",
            "H1": "1h",
            "M15": "15min",
            "M5": "5min"
        }

        checked_at = datetime.now(timezone.utc)

        message = (
            "🔍 فحص بيانات سلطان الذهب AI\n\n"
            f"وقت الفحص: {checked_at:%Y-%m-%d %H:%M:%S} UTC\n\n"
        )

        for name, interval in timeframes.items():
            result = check_candle_data(interval)

            latest_time = datetime.strptime(
                result["latest"],
                "%Y-%m-%d %H:%M:%S"
            ).replace(tzinfo=timezone.utc)

            expected_close = (
                latest_time + TIMEFRAME_DURATIONS[name]
            )

            age_minutes = (
                checked_at - expected_close
            ).total_seconds() / 60

            order_status = (
                "🟢 صحيح"
                if result["correct_order"]
                else "🔴 غير صحيح"
            )

            message += (
                f"📊 {name}\n"
                f"عدد الشموع: {result['count']}\n"
                f"أحدث شمعة: {result['latest']} UTC\n"
                f"العمر المحسوب: {age_minutes:.1f} دقيقة\n"
                f"ترتيب الشموع: {order_status}\n\n"
            )

        message += (
            "ℹ️ هذا قياس أولي لعمر الشموع، "
            "وليس حكماً نهائياً على صلاحية البيانات."
        )

        await update.message.reply_text(message)

    except Exception:
        logger.exception("Candle data check failed")
        await update.message.reply_text(
            "⚠️ تعذر فحص بيانات الشموع حالياً."
        )


async def analyze(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        # منع التحليل خلال الإغلاق الأسبوعي المعتاد
        state, session_message = get_market_session()

        if state == "closed":
            await update.message.reply_text(
                "👑 سلطان الذهب AI\n\n"
                "🔴 السوق مغلق\n\n"
                f"السبب: {session_message}\n\n"
                "تم إيقاف التحليل مؤقتاً.\n"
                "يمكنك طلب التحليل بعد عودة السوق "
                "ضمن ساعات التداول المعتادة.\n\n"
                "⚠️ لا توجد إشارة تداول."
            )
            return

        h4_candles = get_gold_candles("4h", 100)
        h1_candles = get_gold_candles("1h", 100)
        m15_candles = get_gold_candles("15min", 100)
        m5_candles = get_gold_candles("5min", 100)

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
