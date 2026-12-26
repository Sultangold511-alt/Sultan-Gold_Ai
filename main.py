
import os
import asyncio
import logging

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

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
    evaluate_signal,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET")
RENDER_URL = os.getenv("RENDER_EXTERNAL_URL")

DAMASCUS = ZoneInfo("Asia/Damascus")
MAX_SIGNALS_PER_DAY = 4
MONITOR_INTERVAL = 60

TIMEFRAMES = {
    "H4": "4h",
    "H1": "1h",
    "M15": "15min",
    "M5": "5min",
}

monitor_task = None


def scan_market():
    state, message = get_market_session()

    if state == "closed":
        return None, None, message

    candles = {}

    for name, interval in TIMEFRAMES.items():
        candles[name] = get_gold_candles(
            interval=interval,
            outputsize=100
        )

        freshness = check_candle_freshness(
            candles[name],
            interval
        )

        if not freshness["fresh"]:
            return None, None, (
                f"بيانات {name} غير صالحة: "
                f"{freshness['message']}"
            )

    signal = evaluate_signal(
        candles["H4"],
        candles["H1"],
        candles["M15"],
        candles["M5"],
    )

    candle_time = candles["M5"][0]["datetime"]

    return signal, candle_time, None


def format_signal(signal):
    return (
        "👑 سلطان الذهب AI\n\n"
        "🚨 فرصة تداول تجريبية\n\n"
        f"التصنيف: {signal['grade']}\n"
        f"الاتجاه: {signal['direction']}\n\n"
        f"سعر الدخول: {signal['entry']}\n"
        f"وقف الخسارة: {signal['stop_loss']}\n"
        f"الهدف الأول: {signal['target_1']}\n"
        f"الهدف الثاني: {signal['target_2']}\n"
        f"العائد إلى المخاطرة: 1:{signal['risk_reward_1']}\n\n"
        f"سبب الإشارة: {signal['reason']}\n\n"
        "⚠️ إشارة تجريبية غير مثبتة تاريخياً.\n"
        "ليست نصيحة مالية. التداول ينطوي على مخاطر."
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.application.bot_data["owner_chat_id"] = (
        update.effective_chat.id
    )

    await update.message.reply_text(
        "👑 أهلاً بك في سلطان الذهب AI\n\n"
        "🟢 تم تسجيل هذا الحساب لاستقبال التنبيهات.\n"
        "📡 المراقبة التلقائية مفعّلة أثناء عمل الخدمة.\n"
        "🎯 التصنيفات المستهدفة: A+ و A فقط.\n"
        "🔒 التنبيهات لهذا الحساب فقط.\n\n"
        "استخدم /status لفحص البوت."
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🟢 البوت يعمل.\n"
        "📡 المراقبة التلقائية مهيأة."
    )


async def market_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        state, message = get_market_session()
        icon = "🔴" if state == "closed" else "🟡"
        now = datetime.now(timezone.utc)

        await update.message.reply_text(
            "👑 سلطان الذهب AI\n\n"
            "🌍 فحص حالة سوق الذهب\n\n"
            f"الحالة: {icon} {message}\n"
            f"وقت الفحص: {now:%Y-%m-%d %H:%M:%S} UTC\n\n"
            "ℹ️ الجدول الأسبوعي تقريبي، "
            "ولا يتحقق من عطلات الوسيط."
        )

    except Exception:
        logger.exception("Market session check failed")
        await update.message.reply_text(
            "⚠️ تعذر فحص حالة السوق."
        )


async def price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        candles = await asyncio.to_thread(
            get_gold_candles, "5min", 2
        )
        latest = candles[0]

        await update.message.reply_text(
            "🟡 بيانات الذهب من Twelve Data\n\n"
            f"آخر إغلاق: {latest['close']}\n"
            f"وقت الشمعة: {latest['datetime']} UTC\n\n"
            "هذه بيانات سعرية وليست إشارة تداول."
        )

    except Exception:
        logger.exception("Gold price request failed")
        await update.message.reply_text(
            "⚠️ تعذر جلب بيانات الذهب حالياً."
        )


async def data_check(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        message = (
            "🔍 فحص بيانات سلطان الذهب AI\n\n"
            f"وقت الفحص: {datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} UTC\n\n"
        )

        for name, interval in TIMEFRAMES.items():
            candles = await asyncio.to_thread(
                get_gold_candles, interval, 100
            )

            result = await asyncio.to_thread(
                check_candle_data, interval
            )

            freshness = check_candle_freshness(
                candles, interval
            )

            message += (
                f"📊 {name}\n"
                f"عدد الشموع: {result['count']}\n"
                f"أحدث شمعة: {result['latest']} UTC\n"
                f"الحداثة: {freshness['message']}\n"
                f"الترتيب: {'صحيح' if result['correct_order'] else 'غير صحيح'}\n\n"
            )

        await update.message.reply_text(message)

    except Exception:
        logger.exception("Candle data check failed")
        await update.message.reply_text(
            "⚠️ تعذر فحص بيانات الشموع."
        )


async def analyze(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        signal, candle_time, error = await asyncio.to_thread(
            scan_market
        )

        if error:
            await update.message.reply_text(
                f"⚠️ تعذر إصدار إشارة.\n{error}"
            )
            return

        if not signal or not signal.get("valid"):
            reason = (
                signal.get("reason", "لا توجد فرصة مناسبة")
                if signal else "لا توجد فرصة مناسبة"
            )

            await update.message.reply_text(
                "👑 سلطان الذهب AI\n\n"
                f"🔍 نتيجة التحليل: {reason}\n"
                "لا توجد إشارة تداول حالياً."
            )
            return

        await update.message.reply_text(
            format_signal(signal)
        )

    except Exception:
        logger.exception("Analysis failed")
        await update.message.reply_text(
            "⚠️ تعذر تحليل الذهب حالياً."
        )


async def automatic_monitor(app: Application):
    logger.info("Automatic gold monitor started")

    while True:
        try:
            chat_id = app.bot_data.get("owner_chat_id")

            if chat_id:
                signal, candle_time, error = (
                    await asyncio.to_thread(scan_market)
                )

                if error:
                    logger.info("Monitor skipped: %s", error)

                elif signal and signal.get("valid"):
                    now = datetime.now(DAMASCUS)
                    today = now.date()

                    if app.bot_data.get("signal_day") != today:
                        app.bot_data["signal_day"] = today
                        app.bot_data["daily_signal_count"] = 0

                    last_key = app.bot_data.get("last_signal_key")
                    signal_key = (
                        candle_time,
                        signal["direction"],
                        signal["grade"],
                    )

                    count = app.bot_data.get(
                        "daily_signal_count", 0
                    )

                    if signal_key != last_key and count < MAX_SIGNALS_PER_DAY:
                        await app.bot.send_message(
                            chat_id=chat_id,
                            text=format_signal(signal)
                        )

                        app.bot_data["last_signal_key"] = signal_key
                        app.bot_data["daily_signal_count"] = count + 1

                        logger.info(
                            "Automatic signal sent: %s",
                            signal_key
                        )

        except asyncio.CancelledError:
            raise

        except Exception:
            logger.exception("Automatic monitor error")

        await asyncio.sleep(MONITOR_INTERVAL)


async def post_init(app: Application):
    global monitor_task
    monitor_task = asyncio.create_task(
        automatic_monitor(app)
    )


async def post_shutdown(app: Application):
    global monitor_task

    if monitor_task:
        monitor_task.cancel()

        try:
            await monitor_task
        except asyncio.CancelledError:
            pass


def main():
    if not TOKEN or not WEBHOOK_SECRET or not RENDER_URL:
        raise RuntimeError(
            "Missing required environment variables"
        )

    app = (
        Application.builder()
        .token(TOKEN)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )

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
