
import os
import asyncio
import logging

from datetime import datetime
from zoneinfo import ZoneInfo

from telegram import (
    Update,
    ReplyKeyboardMarkup,
    KeyboardButton,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

from market_data import (
    get_market_candles,
    check_candle_freshness,
)

from market_session import get_market_session
from analysis import evaluate_signal

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET")
RENDER_URL = os.getenv("RENDER_EXTERNAL_URL")

DAMASCUS = ZoneInfo("Asia/Damascus")

MAX_SIGNALS_PER_DAY = 4
MONITOR_INTERVAL = 180

TIMEFRAMES = {
    "H4": "4h",
    "H1": "1h",
    "M15": "15min",
    "M5": "5min",
}

ASSETS = {
    "GOLD": {
        "symbol": "XAU/USD",
        "name": "الذهب",
        "crypto": False,
    },
    "BTC": {
        "symbol": "BTC/USD",
        "name": "البيتكوين",
        "crypto": True,
    },
}

# أزرار لوحة التحكم
BTN_GOLD = "🟡 تحليل الذهب"
BTN_BTC = "₿ تحليل البيتكوين"
BTN_STATUS = "📊 حالة البوت"
BTN_PRICES = "💰 الأسعار"
BTN_PAUSE = "⏸️ إيقاف التنبيهات"
BTN_RESUME = "🟢 تشغيل التنبيهات"

def main_menu():
    keyboard = [
        [
            KeyboardButton(BTN_GOLD),
            KeyboardButton(BTN_BTC),
        ],
        [
            KeyboardButton(BTN_STATUS),
            KeyboardButton(BTN_PRICES),
        ],
        [
            KeyboardButton(BTN_PAUSE),
            KeyboardButton(BTN_RESUME),
        ],
    ]

    return ReplyKeyboardMarkup(
        keyboard,
        resize_keyboard=True,
        is_persistent=True,
    )


monitor_task = None


def scan_market(symbol, crypto=False):
    if not crypto:
        state, message = get_market_session()

        if state == "closed":
            return None, None, message

    candles = {}

    for name, interval in TIMEFRAMES.items():
        candles[name] = get_market_candles(
            symbol=symbol,
            interval=interval,
            outputsize=100,
        )

        freshness = check_candle_freshness(
            candles[name],
            interval,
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


def format_signal(signal, asset_name):
    return (
        "👑 سلطان الذهب AI\n\n"
        f"📊 الأصل: {asset_name}\n"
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


async def is_owner(update, context):
    owner_id = context.application.bot_data.get("owner_chat_id")
    chat_id = update.effective_chat.id if update.effective_chat else None

    if owner_id is None or chat_id != owner_id:
        if update.message:
            await update.message.reply_text(
                "🔒 هذا البوت مخصص لصاحبه فقط."
            )
        return False

    return True


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    owner_id = context.application.bot_data.get("owner_chat_id")

    if owner_id is None:
        context.application.bot_data["owner_chat_id"] = chat_id

    elif owner_id != chat_id:
        await update.message.reply_text(
            "🔒 البوت مخصص لصاحبه فقط."
        )
        return

    await update.message.reply_text(
        "👑 أهلاً بك في سلطان الذهب AI\n\n"
        "🟢 تم تسجيل حساب المالك.\n"
        "📡 المراقبة التلقائية مفعّلة.\n\n"
        "📊 الأصول:\n"
        "🟡 الذهب XAU/USD\n"
        "₿ البيتكوين BTC/USD\n\n"
        "🎯 التصنيفات المستهدفة: A+ و A فقط.\n"
        "🔒 لا يوجد تنفيذ آلي للصفقات.\n\n"
        "اختر الخدمة من لوحة الأزرار بالأسفل 👇",
        reply_markup=main_menu(),
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_owner(update, context):
        return

    now = datetime.now(DAMASCUS)
    paused = context.application.bot_data.get(
        "alerts_paused", False
    )

    today = now.date()
    signal_day = context.application.bot_data.get("signal_day")

    if signal_day != today:
        count = 0
    else:
        count = context.application.bot_data.get(
            "daily_signal_count", 0
        )

    last_scan = context.application.bot_data.get(
        "last_scan_at", "لم يبدأ الفحص بعد"
    )

    await update.message.reply_text(
        "👑 سلطان الذهب AI\n\n"
        "🟢 الخدمة تعمل\n"
        "📡 المراقبة التلقائية مفعّلة\n"
        f"🔔 التنبيهات: {'⏸️ متوقفة' if paused else '🟢 مفعّلة'}\n\n"
        f"📊 إشارات اليوم: {count}/{MAX_SIGNALS_PER_DAY}\n"
        f"🕒 آخر فحص: {last_scan}\n"
        f"📅 الوقت: {now:%Y-%m-%d %H:%M:%S}",
        reply_markup=main_menu(),
    )


async def market_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_owner(update, context):
        return

    try:
        state, message = get_market_session()
        icon = "🔴" if state == "closed" else "🟡"

        await update.message.reply_text(
            "👑 سلطان الذهب AI\n\n"
            f"الذهب: {icon} {message}\n"
            "البيتكوين: 🟢 يعمل على مدار الساعة\n\n"
            "ℹ️ جدول الذهب الأسبوعي تقريبي.",
            reply_markup=main_menu(),
        )

    except Exception:
        logger.exception("Market session check failed")
        await update.message.reply_text(
            "⚠️ تعذر فحص حالة السوق.",
            reply_markup=main_menu(),
        )


async def price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_owner(update, context):
        return

    try:
        candles = await asyncio.to_thread(
            get_market_candles, "XAU/USD", "5min", 2
        )

        await update.message.reply_text(
            "🟡 بيانات الذهب\n\n"
            f"آخر إغلاق: {candles[0]['close']}\n"
            f"وقت الشمعة: {candles[0]['datetime']} UTC\n"
            "هذه بيانات سعرية وليست إشارة تداول.",
            reply_markup=main_menu(),
        )

    except Exception:
        logger.exception("Gold price request failed")
        await update.message.reply_text(
            "⚠️ تعذر جلب بيانات الذهب حالياً.",
            reply_markup=main_menu(),
        )


async def btc_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_owner(update, context):
        return

    try:
        candles = await asyncio.to_thread(
            get_market_candles, "BTC/USD", "5min", 2
        )

        await update.message.reply_text(
            "₿ بيانات البيتكوين\n\n"
            f"آخر إغلاق: {candles[0]['close']}\n"
            f"وقت الشمعة: {candles[0]['datetime']} UTC\n"
            "هذه بيانات سعرية وليست إشارة تداول.",
            reply_markup=main_menu(),
        )

    except Exception:
        logger.exception("Bitcoin price request failed")
        await update.message.reply_text(
            "⚠️ تعذر جلب بيانات البيتكوين حالياً. "
            "قد لا يكون الزوج متاحاً لدى مزود البيانات.",
            reply_markup=main_menu(),
        )


async def prices(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_owner(update, context):
        return

    try:
        gold, btc = await asyncio.gather(
            asyncio.to_thread(
                get_market_candles, "XAU/USD", "5min", 2
            ),
            asyncio.to_thread(
                get_market_candles, "BTC/USD", "5min", 2
            ),
        )

        await update.message.reply_text(
            "👑 سلطان الذهب AI\n"
            "💰 آخر بيانات الأسعار\n\n"
            "🟡 الذهب XAU/USD\n"
            f"آخر إغلاق: {gold[0]['close']}\n"
            f"الوقت: {gold[0]['datetime']} UTC\n\n"
            "₿ البيتكوين BTC/USD\n"
            f"آخر إغلاق: {btc[0]['close']}\n"
            f"الوقت: {btc[0]['datetime']} UTC\n\n"
            "هذه بيانات سعرية وليست إشارات تداول.",
            reply_markup=main_menu(),
        )

    except Exception:
        logger.exception("Combined prices request failed")
        await update.message.reply_text(
            "⚠️ تعذر جلب أسعار الأصلين حالياً.",
            reply_markup=main_menu(),
        )


async def data_check(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_owner(update, context):
        return

    try:
        message = (
            "🔍 فحص بيانات سلطان الذهب AI\n\n"
            f"وقت الفحص: {datetime.now(DAMASCUS):%Y-%m-%d %H:%M:%S}\n\n"
        )

        for asset_key, asset in ASSETS.items():
            message += f"📊 {asset['name']}\n"

            for name, interval in TIMEFRAMES.items():
                candles = await asyncio.to_thread(
                    get_market_candles,
                    asset["symbol"],
                    interval,
                    100,
                )

                freshness = check_candle_freshness(
                    candles, interval
                )

                message += (
                    f"{name}: {len(candles)} شمعة\n"
                    f"الأحدث: {candles[0]['datetime']} UTC\n"
                    f"الحداثة: {freshness['message']}\n\n"
                )

        await update.message.reply_text(
            message,
            reply_markup=main_menu(),
        )

    except Exception:
        logger.exception("Candle data check failed")
        await update.message.reply_text(
            "⚠️ تعذر فحص البيانات. راجع سجل الخدمة.",
            reply_markup=main_menu(),
        )


async def analyze_asset(update, context, asset_key):
    if not await is_owner(update, context):
        return

    asset = ASSETS[asset_key]

    try:
        signal, candle_time, error = await asyncio.to_thread(
            scan_market,
            asset["symbol"],
            asset["crypto"],
        )

        if error:
            await update.message.reply_text(
                f"⚠️ تعذر إصدار إشارة {asset['name']}.\n{error}",
                reply_markup=main_menu(),
            )
            return

        if not signal or not signal.get("valid"):
            reason = (
                signal.get("reason", "لا توجد فرصة مناسبة")
                if signal else "لا توجد فرصة مناسبة"
            )

            await update.message.reply_text(
                "👑 سلطان الذهب AI\n\n"
                f"📊 الأصل: {asset['name']}\n"
                f"🔍 نتيجة التحليل: {reason}\n"
                "لا توجد إشارة تداول حالياً.",
                reply_markup=main_menu(),
            )
            return

        await update.message.reply_text(
            format_signal(signal, asset["name"]),
            reply_markup=main_menu(),
        )

    except Exception:
        logger.exception("%s analysis failed", asset_key)
        await update.message.reply_text(
            f"⚠️ تعذر تحليل {asset['name']} حالياً.",
            reply_markup=main_menu(),
        )


async def analyze(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await analyze_asset(update, context, "GOLD")


async def analyze_btc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await analyze_asset(update, context, "BTC")


async def test_alert(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_owner(update, context):
        return

    await update.message.reply_text(
        "👑 سلطان الذهب AI\n\n"
        "🧪 هذا تنبيه تجريبي لاختبار وصول الرسائل.\n\n"
        "🟡 الذهب: XAU/USD\n"
        "₿ البيتكوين: BTC/USD\n\n"
        "هذا ليس تحليلاً ولا إشارة تداول.",
        reply_markup=main_menu(),
    )


async def pause(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_owner(update, context):
        return

    context.application.bot_data["alerts_paused"] = True

    await update.message.reply_text(
        "⏸️ تم إيقاف إرسال التنبيهات مؤقتاً.\n"
        "المراقبة والفحص مستمران.",
        reply_markup=main_menu(),
    )


async def resume(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_owner(update, context):
        return

    context.application.bot_data["alerts_paused"] = False

    await update.message.reply_text(
        "🟢 تم استئناف إرسال التنبيهات.\n"
        "المراقبة مستمرة للذهب والبيتكوين.",
        reply_markup=main_menu(),
    )


# استقبال ضغطات أزرار لوحة التحكم
async def menu_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_owner(update, context):
        return

    text = update.message.text

    if text == BTN_GOLD:
        await analyze(update, context)

    elif text == BTN_BTC:
        await analyze_btc(update, context)

    elif text == BTN_STATUS:
        await status(update, context)

    elif text == BTN_PRICES:
        await prices(update, context)

    elif text == BTN_PAUSE:
        await pause(update, context)

    elif text == BTN_RESUME:
        await resume(update, context)


async def automatic_monitor(app: Application):
    logger.info("Automatic gold and bitcoin monitor started")

    while True:
        try:
            chat_id = app.bot_data.get("owner_chat_id")

            if chat_id:
                now = datetime.now(DAMASCUS)
                today = now.date()

                if app.bot_data.get("signal_day") != today:
                    app.bot_data["signal_day"] = today
                    app.bot_data["daily_signal_count"] = 0
                    app.bot_data["last_signal_keys"] = {}

                if "daily_signal_count" not in app.bot_data:
                    app.bot_data["daily_signal_count"] = 0

                for asset_key, asset in ASSETS.items():
                    try:
                        signal, candle_time, error = (
                            await asyncio.to_thread(
                                scan_market,
                                asset["symbol"],
                                asset["crypto"],
                            )
                        )

                        app.bot_data["last_scan_at"] = (
                            datetime.now(DAMASCUS).strftime(
                                "%Y-%m-%d %H:%M:%S"
                            )
                        )

                        if error:
                            logger.info(
                                "%s monitor skipped: %s",
                                asset_key,
                                error,
                            )
                            continue

                        if not signal or not signal.get("valid"):
                            logger.info(
                                "%s: no valid signal",
                                asset_key,
                            )
                            continue

                        if app.bot_data.get("alerts_paused", False):
                            logger.info(
                                "%s signal found, alerts paused",
                                asset_key,
                            )
                            continue

                        last_keys = app.bot_data.get(
                            "last_signal_keys", {}
                        )

                        signal_key = (
                            candle_time,
                            signal["direction"],
                            signal["grade"],
                        )

                        count = app.bot_data.get(
                            "daily_signal_count", 0
                        )

                        if (
                            signal_key != last_keys.get(asset_key)
                            and count < MAX_SIGNALS_PER_DAY
                        ):
                            await app.bot.send_message(
                                chat_id=chat_id,
                                text=format_signal(
                                    signal,
                                    asset["name"],
                                ),
                            )

                            last_keys[asset_key] = signal_key
                            app.bot_data["last_signal_keys"] = last_keys

                            app.bot_data["daily_signal_count"] = count + 1

                            logger.info(
                                "%s automatic signal sent: %s",
                                asset_key,
                                signal_key,
                            )

                    except Exception:
                        logger.exception(
                            "%s monitor scan failed",
                            asset_key,
                        )

        except asyncio.CancelledError:
            raise

        except Exception:
            logger.exception("Automatic monitor error")

        await asyncio.sleep(MONITOR_INTERVAL)


async def post_init(app: Application):
    global monitor_task

    if monitor_task is None or monitor_task.done():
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

        monitor_task = None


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
    app.add_handler(CommandHandler("btc_price", btc_price))
    app.add_handler(CommandHandler("prices", prices))
    app.add_handler(CommandHandler("analyze", analyze))
    app.add_handler(CommandHandler("analyze_btc", analyze_btc))
    app.add_handler(CommandHandler("data_check", data_check))
    app.add_handler(CommandHandler("market_status", market_status))
    app.add_handler(CommandHandler("test_alert", test_alert))
    app.add_handler(CommandHandler("pause", pause))
    app.add_handler(CommandHandler("resume", resume))

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            menu_router,
        )
    )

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
