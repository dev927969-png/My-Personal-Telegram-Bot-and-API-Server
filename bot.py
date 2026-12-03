
import os
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Namaste bhai! Telegram Bot successfully started! ❤️"
    )

def main():
    token = os.environ.get("BOT_TOKEN")

    if not token:
        raise ValueError("BOT_TOKEN is missing in Render")

    app = Application.builder().token(token).build()

    app.add_handler(CommandHandler("start", start))

    print("Telegram Bot is running...")
    app.run_polling()

if __name__ == "__main__":
    main()

