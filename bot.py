
import os
import sqlite3
import logging

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)

# Railway Variables से ये मान मिलेंगे
BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_USER_ID = os.getenv("ADMIN_USER_ID")
DB_PATH = os.getenv("DB_PATH", "bot.db")


def get_db():
    folder = os.path.dirname(DB_PATH)

    if folder:
        os.makedirs(folder, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS accounts (
            account_id TEXT PRIMARY KEY,
            name TEXT NOT NULL DEFAULT '',
            active INTEGER NOT NULL DEFAULT 1
        )
    """)

    return conn


def is_admin(update: Update) -> bool:
    user = update.effective_user

    return bool(
        user
        and ADMIN_USER_ID
        and str(user.id) == ADMIN_USER_ID
    )


async def admin_only(update: Update) -> bool:
    if not is_admin(update):
        await update.effective_message.reply_text(
            "इस Bot को इस्तेमाल करने की अनुमति नहीं है।"
        )
        return False

    return True


async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if not await admin_only(update):
        return

    await update.effective_message.reply_text(
        "नमस्ते! आपका Controller चालू है।\n\n"
        "/help - सभी कमांड देखें\n"
        "/addid ID नाम - ID जोड़ें\n"
        "/listids - ID की सूची\n"
        "/stopid ID - ID रोकें\n"
        "/startid ID - ID फिर चालू करें\n"
        "/setname ID नया_नाम - नाम बदलें\n"
        "/status - कुल रिकॉर्ड देखें"
    )


async def help_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if not await admin_only(update):
        return

    await update.effective_message.reply_text(
        "कमांड:\n"
        "/addid ID नाम\n"
        "/listids\n"
        "/stopid ID\n"
        "/startid ID\n"
        "/setname ID नया_नाम\n"
        "/status"
    )


async def add_id(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if not await admin_only(update):
        return

    if not context.args:
        await update.effective_message.reply_text(
            "उदाहरण: /addid 12345 MyAccount"
        )
        return

    account_id = context.args[0].strip()
    name = " ".join(context.args[1:]).strip()

    if len(account_id) > 128:
        await update.effective_message.reply_text(
            "ID बहुत लंबी है।"
        )
        return

    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO accounts (account_id, name, active)
            VALUES (?, ?, 1)
            ON CONFLICT(account_id)
            DO UPDATE SET name=excluded.name, active=1
            """,
            (account_id, name),
        )

    await update.effective_message.reply_text(
        f"ID {account_id} का रिकॉर्ड सेव हो गया।"
    )


async def list_ids(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if not await admin_only(update):
        return

    with get_db() as conn:
        rows = conn.execute(
            "SELECT account_id, name, active FROM accounts "
            "ORDER BY account_id LIMIT 50"
        ).fetchall()

    if not rows:
        await update.effective_message.reply_text(
            "अभी कोई ID सेव नहीं है।"
        )
        return

    lines = ["तुम्हारी ID सूची:"]

    for account_id, name, active in rows:
        state = "चालू" if active else "रुकी हुई"
        lines.append(
            f"{account_id} | {name or 'बिना नाम'} | {state}"
        )

    await update.effective_message.reply_text(
        "\n".join(lines)
    )


async def change_active(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    active: int,
):
    if not await admin_only(update):
        return

    if len(context.args) != 1:
        await update.effective_message.reply_text(
            "उदाहरण: /stopid 12345"
        )
        return

    account_id = context.args[0].strip()

    with get_db() as conn:
        cursor = conn.execute(
            "UPDATE accounts SET active=? WHERE account_id=?",
            (active, account_id),
        )

    if cursor.rowcount == 0:
        message = "यह ID सूची में नहीं मिली।"
    else:
        message = (
            "ID रोक दी गई।"
            if active == 0
            else "ID फिर चालू कर दी गई।"
        )

    await update.effective_message.reply_text(message)


async def stop_id(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    await change_active(update, context, 0)


async def start_id(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    await change_active(update, context, 1)


async def set_name(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if not await admin_only(update):
        return

    if len(context.args) < 2:
        await update.effective_message.reply_text(
            "उदाहरण: /setname 12345 NewName"
        )
        return

    account_id = context.args[0].strip()
    name = " ".join(context.args[1:]).strip()

    with get_db() as conn:
        cursor = conn.execute(
            "UPDATE accounts SET name=? WHERE account_id=?",
            (name, account_id),
        )

    message = (
        "नाम बदल दिया गया।"
        if cursor.rowcount
        else "यह ID सूची में नहीं मिली।"
    )

    await update.effective_message.reply_text(message)


async def status(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    if not await admin_only(update):
        return

    with get_db() as conn:
        total, active = conn.execute(
            "SELECT COUNT(*), "
            "COALESCE(SUM(active), 0) FROM accounts"
        ).fetchone()

    await update.effective_message.reply_text(
        f"कुल ID रिकॉर्ड: {total}\n"
        f"चालू रिकॉर्ड: {active}\n"
        f"रुके हुए रिकॉर्ड: {total - active}"
    )


def main():
    if not BOT_TOKEN:
        raise RuntimeError(
            "Railway Variables में BOT_TOKEN सेट नहीं है।"
        )

    if not ADMIN_USER_ID or not ADMIN_USER_ID.isdigit():
        raise RuntimeError(
            "Railway Variables में ADMIN_USER_ID सही सेट नहीं है।"
        )

    get_db().close()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("addid", add_id))
    app.add_handler(CommandHandler("listids", list_ids))
    app.add_handler(CommandHandler("stopid", stop_id))
    app.add_handler(CommandHandler("startid", start_id))
    app.add_handler(CommandHandler("setname", set_name))
    app.add_handler(CommandHandler("status", status))

    logger.info("Telegram Controller started.")

    app.run_polling()


if __name__ == "__main__":
    main()
