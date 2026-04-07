"""Telegram bot — Primary user interface for MoneyBot."""

import asyncio
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler, filters, ContextTypes
)
from loguru import logger

from config.settings import TELEGRAM_BOT_TOKEN, TELEGRAM_CREATOR_CHAT_ID
from agents.orchestrator import Orchestrator


orchestrator: Orchestrator | None = None


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command."""
    user_id = update.effective_user.id
    username = update.effective_user.username or "User"

    # Register user
    from config.database import get_db
    db = get_db()
    db.execute(
        "INSERT OR IGNORE INTO users (telegram_id, username) VALUES (?, ?)",
        (str(user_id), username)
    )
    db.commit()
    user = db.execute("SELECT id FROM users WHERE telegram_id = ?", (str(user_id),)).fetchone()
    db.close()

    welcome = (
        f"👋 Welcome to **MoneyBot**, {username}!\n\n"
        "I'm your autonomous revenue generation agent. I work 24/7 to help you earn money passively.\n\n"
        "**How it works:**\n"
        "1. Tell me your revenue goal (e.g., '500€/month')\n"
        "2. I analyze your profile and pick the best strategy\n"
        "3. I create content, products, and manage distribution\n"
        "4. You earn 85%, creator gets 15%\n\n"
        "**Commands:**\n"
        "/start — This message\n"
        "/status — Current progress\n"
        "/report — Revenue report\n"
        "/next — Execute next step\n"
        "/help — All commands\n\n"
        "💡 **To begin**, just tell me your goal!\n"
        "Example: 'Generate 500€/month from AI content'"
    )

    await update.message.reply_text(welcome, parse_mode="Markdown")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle all text messages."""
    if not orchestrator:
        await update.message.reply_text("⚠️ Bot is starting up, please wait...")
        return

    user_id = update.effective_user.id
    text = update.message.text

    # Get internal user ID
    from config.database import get_db
    db = get_db()
    user = db.execute("SELECT id FROM users WHERE telegram_id = ?", (str(user_id),)).fetchone()
    db.close()

    if not user:
        await update.message.reply_text("Please /start first!")
        return

    # Show typing indicator
    await update.message.chat.send_action("typing")

    # Process through orchestrator
    try:
        response = await orchestrator.handle_user_message(user["id"], text)
        # Split long messages (Telegram limit = 4096 chars)
        for i in range(0, len(response), 4000):
            await update.message.reply_text(response[i:i+4000], parse_mode="Markdown")
    except Exception as e:
        logger.error(f"Error handling message: {e}")
        await update.message.reply_text(f"❌ Error: {str(e)[:200]}")


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /status command."""
    if not orchestrator:
        return
    from config.database import get_db
    db = get_db()
    user = db.execute(
        "SELECT id FROM users WHERE telegram_id = ?",
        (str(update.effective_user.id),)
    ).fetchone()
    db.close()
    if user:
        response = await orchestrator._get_status(user["id"])
        await update.message.reply_text(response, parse_mode="Markdown")


async def report_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /report command."""
    if not orchestrator:
        return
    from config.database import get_db
    db = get_db()
    user = db.execute(
        "SELECT id FROM users WHERE telegram_id = ?",
        (str(update.effective_user.id),)
    ).fetchone()
    db.close()
    if user:
        response = await orchestrator._get_revenue_report(user["id"])
        await update.message.reply_text(response, parse_mode="Markdown")


async def next_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /next command."""
    if not orchestrator:
        return
    from config.database import get_db
    db = get_db()
    user = db.execute(
        "SELECT id FROM users WHERE telegram_id = ?",
        (str(update.effective_user.id),)
    ).fetchone()
    db.close()
    if user:
        await update.message.chat.send_action("typing")
        response = await orchestrator._execute_next(user["id"])
        await update.message.reply_text(response, parse_mode="Markdown")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command."""
    if orchestrator:
        await update.message.reply_text(orchestrator._help_text(), parse_mode="Markdown")


async def notify_creator(app, message: str):
    """Send notification to creator."""
    if TELEGRAM_CREATOR_CHAT_ID:
        try:
            await app.bot.send_message(
                chat_id=TELEGRAM_CREATOR_CHAT_ID,
                text=f"🤖 MoneyBot Creator Alert:\n{message}",
                parse_mode="Markdown",
            )
        except Exception as e:
            logger.error(f"Creator notification failed: {e}")


def run_bot():
    """Start the Telegram bot."""
    global orchestrator

    if not TELEGRAM_BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not set!")
        return

    # Initialize orchestrator
    orchestrator = Orchestrator()
    asyncio.get_event_loop().run_until_complete(orchestrator.initialize())

    # Build Telegram app
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    # Register handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status_command))
    app.add_handler(CommandHandler("report", report_command))
    app.add_handler(CommandHandler("next", next_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("MoneyBot Telegram bot starting...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    run_bot()
