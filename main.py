
import os
import logging

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
)

from market_data import get_gold_candles
from analysis import analyze_trend

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET")
RENDER_URL = os.getenv("RENDER_EXTERNAL_URL")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👑 أهلاً بك في سلطان الذهب AI\n\n"
        "نظام تحليل الذهب XAU/USD\n"
        "محرك التحليل قيد التجهيز.\n\n"
        "SULTAN GOLD AI"
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🟢 البوت يعمل.\n"
        "محرك تحليل الذهب قيد التجهيز."
    )


async def price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        candles = get_gold_candles(
            interval="5min",
            outputsize=2
        )

        latest = candles[0]

        await update.message.reply_text(
            "🟡 بيانات الذهب من Twelve Data\n\n"
            f"السعر: {latest['close']}\n"
            f"وقت آخر شمعة: {latest['datetime']}\n\n"
            "هذه بيانات سعرية وليست إشارة تداول."
        )

    except Exception:
        logger.exception("Gold price request failed")
        await update.message.reply_text(
            "⚠️ تعذر جلب بيانات الذهب حالياً."
        )


async def analyze(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        candles = get_gold_candles(
            interval="1h",
            outputsize=100
        )

        result = analyze_trend(candles)

        message = (
            "👑 سلطان الذهب AI\n\n"
            "📊 تحليل الاتجاه العام للذهب XAU/USD\n\n"
            f"الاتجاه: {result['trend']}\n"
            f"قوة الاتجاه: {result['strength']}\n"
        )

        if "short_average" in result:
            message += (
                f"المتوسط القصير: {result['short_average']}\n"
                f"المتوسط الطويل: {result['long_average']}\n"
            )

        message += (
            "\n⚠️ هذا تحليل فني أولي وليس نصيحة مالية. "
            "لا توجد إشارة دخول معتمدة."
        )

        await update.message.reply_text(message)

    except Exception:
        logger.exception("Trend analysis failed")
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
