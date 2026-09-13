import os
import logging
import json
from datetime import time
from pathlib import Path
from typing import Set

import httpx
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

# ---------- Config ----------
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("TELEGRAM_BOT_TOKEN environment variable is not set")

COINS = {
    "BTC": "bitcoin",
    "ETH": "ethereum",
    "SOL": "solana",
}
COINGECKO_URL = "https://api.coingecko.com/api/v3/simple/price"
SUBSCRIBERS_FILE = Path(os.environ.get("SUBSCRIBERS_FILE", "subscribers.json"))
DAILY_ALERT_HOUR = int(os.environ.get("DAILY_ALERT_HOUR", "9"))
DAILY_ALERT_MINUTE = int(os.environ.get("DAILY_ALERT_MINUTE", "0"))
HTTP_TIMEOUT = 10.0

# ---------- Logging ----------
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("crypto-bot")


# ---------- Subscriber storage ----------
def load_subscribers() -> Set[int]:
    if not SUBSCRIBERS_FILE.exists():
        return set()
    try:
        with SUBSCRIBERS_FILE.open("r", encoding="utf-8") as f:
            return set(json.load(f))
    except (json.JSONDecodeError, OSError) as e:
        logger.error("Failed to load subscribers: %s", e)
        return set()


def save_subscribers(subs: Set[int]) -> None:
    try:
        with SUBSCRIBERS_FILE.open("w", encoding="utf-8") as f:
            json.dump(sorted(subs), f)
    except OSError as e:
        logger.error("Failed to save subscribers: %s", e)


# ---------- Price fetching ----------
async def fetch_prices() -> dict:
    params = {
        "ids": ",".join(COINS.values()),
        "vs_currencies": "usd",
        "include_24hr_change": "true",
    }
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        resp = await client.get(COINGECKO_URL, params=params)
        resp.raise_for_status()
        return resp.json()


def format_prices(data: dict) -> str:
    lines = ["*Current Crypto Prices* (USD)", ""]
    for symbol, coin_id in COINS.items():
        info = data.get(coin_id, {})
        price = info.get("usd")
        change = info.get("usd_24h_change")
        if price is None:
            lines.append(f"`{symbol}`: unavailable")
            continue
        arrow = "📈" if (change or 0) >= 0 else "📉"
        change_str = f"{change:+.2f}%" if change is not None else "n/a"
        lines.append(f"`{symbol}`: ${price:,.2f} {arrow} {change_str}")
    return "\n".join(lines)


def main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("💰 Price", callback_data="price"),
                InlineKeyboardButton("🔔 Subscribe", callback_data="subscribe"),
            ],
            [
                InlineKeyboardButton("🔕 Unsubscribe", callback_data="unsubscribe"),
                InlineKeyboardButton("❓ Help", callback_data="help"),
            ],
        ]
    )


# ---------- Command handlers ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    text = (
        f"👋 Hello {user.mention_markdown_v2() if user else 'there'}\\!\n\n"
        "I track *BTC*, *ETH*, and *SOL* prices\\.\n\n"
        "Use the buttons below or /help to see commands\\."
    )
    await update.message.reply_text(
        text,
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=main_keyboard(),
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        "*Available commands:*\n\n"
        "/start - Welcome message\n"
        "/price - Get current BTC, ETH, SOL prices\n"
        "/subscribe - Daily price alerts\n"
        "/unsubscribe - Stop daily alerts\n"
        "/help - Show this message"
    )
    await update.message.reply_text(
        text, parse_mode=ParseMode.MARKDOWN, reply_markup=main_keyboard()
    )


async def price(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    try:
        data = await fetch_prices()
        await message.reply_text(
            format_prices(data),
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=main_keyboard(),
        )
    except httpx.HTTPError as e:
        logger.error("Error fetching prices: %s", e)
        await message.reply_text("⚠️ Could not fetch prices right now. Try again later.")


async def subscribe(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    subs: Set[int] = context.bot_data.setdefault("subscribers", set())
    if chat_id in subs:
        text = "✅ You are already subscribed to daily alerts."
    else:
        subs.add(chat_id)
        save_subscribers(subs)
        text = (
            f"🔔 Subscribed! You'll get daily prices at "
            f"{DAILY_ALERT_HOUR:02d}:{DAILY_ALERT_MINUTE:02d} UTC."
        )
    await update.effective_message.reply_text(text, reply_markup=main_keyboard())


async def unsubscribe(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    subs: Set[int] = context.bot_data.setdefault("subscribers", set())
    if chat_id in subs:
        subs.discard(chat_id)
        save_subscribers(subs)
        text = "🔕 Unsubscribed from daily alerts."
    else:
        text = "You weren't subscribed."
    await update.effective_message.reply_text(text, reply_markup=main_keyboard())


# ---------- Callback (inline buttons) ----------
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    action = query.data

    if action == "price":
        try:
            data = await fetch_prices()
            await query.message.reply_text(
                format_prices(data),
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=main_keyboard(),
            )
        except httpx.HTTPError as e:
            logger.error("Error fetching prices: %s", e)
            await query.message.reply_text("⚠️ Could not fetch prices right now.")
    elif action == "subscribe":
        await subscribe(update, context)
    elif action == "unsubscribe":
        await unsubscribe(update, context)
    elif action == "help":
        await help_command(update, context)


# ---------- Daily job ----------
async def daily_broadcast(context: ContextTypes.DEFAULT_TYPE) -> None:
    subs: Set[int] = context.bot_data.get("subscribers", set())
    if not subs:
        return
    try:
        data = await fetch_prices()
    except httpx.HTTPError as e:
        logger.error("Daily broadcast fetch failed: %s", e)
        return

    text = "☀️ *Daily Crypto Update*\n\n" + format_prices(data)
    stale = []
    for chat_id in list(subs):
        try:
            await context.bot.send_message(
                chat_id=chat_id, text=text, parse_mode=ParseMode.MARKDOWN
            )
        except Exception as e:
            logger.warning("Failed to send to %s: %s", chat_id, e)
            stale.append(chat_id)

    if stale:
        for cid in stale:
            subs.discard(cid)
        save_subscribers(subs)


# ---------- Error handler ----------
async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.error("Exception while handling update:", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "⚠️ Something went wrong. Please try again."
            )
        except Exception:
            pass


# ---------- Bootstrap ----------
async def post_init(app: Application) -> None:
    app.bot_data["subscribers"] = load_subscribers()
    logger.info("Loaded %d subscribers", len(app.bot_data["subscribers"]))


def main() -> None:
    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("price", price))
    app.add_handler(CommandHandler("subscribe", subscribe))
    app.add_handler(CommandHandler("unsubscribe", unsubscribe))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_error_handler(error_handler)

    app.job_queue.run_daily(
        daily_broadcast,
        time=time(hour=DAILY_ALERT_HOUR, minute=DAILY_ALERT_MINUTE),
        name="daily_broadcast",
    )

    logger.info("Starting bot...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()