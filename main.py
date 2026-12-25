
import os
import logging
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes
)

logging.basicConfig(level=logging.INFO)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👑 أهلاً بك في سلطان الذهب AI\n\n"
        "نظام تحليل الذهب XAU/USD\n"
        "نحن نعمل على تجهيز محرك التحليل الاحترافي.\n\n"
        "SULTAN GOLD AI"
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🟢 البوت يعمل.\n"
        "محرك تحليل الذهب قيد التجهيز."
    )


def main():
    if not TOKEN:
        raise RuntimeError("Telegram token is missing")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status))

    app.run_polling()


if __name__ == "__main__":
    main()
