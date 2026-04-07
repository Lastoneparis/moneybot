"""Telegram Reporter — Sends periodic reports to user's Telegram channel."""

import json
import httpx
from datetime import datetime
from loguru import logger


class TelegramReporter:
    """Send MoneyBot reports to Telegram."""

    def __init__(self, bot_token: str = "", chat_id: str = "", frequency: str = "daily"):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.frequency = frequency  # "hourly", "daily", "on_revenue"
        self.enabled = bool(bot_token and chat_id)
        self.client = httpx.AsyncClient(timeout=10)
        self.last_report = None

        if self.enabled:
            logger.info(f"Telegram reporter enabled (frequency: {frequency})")

    async def send(self, message: str):
        """Send a message to Telegram."""
        if not self.enabled:
            return

        try:
            url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
            await self.client.post(url, json={
                "chat_id": self.chat_id,
                "text": message,
                "parse_mode": "Markdown",
            })
        except Exception as e:
            logger.error(f"Telegram send failed: {e}")

    async def send_revenue_alert(self, source: str, amount: float, currency: str = "EUR"):
        """Send alert when revenue is generated."""
        if not self.enabled or self.frequency not in ("on_revenue", "hourly"):
            return

        await self.send(
            f"💰 *MoneyBot Revenue!*\n\n"
            f"Source: {source}\n"
            f"Amount: {currency} {amount:.2f}\n"
            f"Time: {datetime.now().strftime('%H:%M:%S')}"
        )

    async def send_opportunity_alert(self, title: str, source: str, value: float):
        """Send alert for high-value opportunities."""
        if not self.enabled:
            return

        await self.send(
            f"🔍 *MoneyBot Opportunity*\n\n"
            f"*{title[:100]}*\n"
            f"Source: {source}\n"
            f"Est. Value: €{value:.0f}"
        )

    async def send_daily_report(self, stats: dict):
        """Send daily summary report."""
        if not self.enabled:
            return

        await self.send(
            f"📊 *MoneyBot Daily Report*\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"Date: {datetime.now().strftime('%Y-%m-%d')}\n\n"
            f"💰 Revenue: €{stats.get('revenue', 0):.2f}\n"
            f"📝 Content created: {stats.get('content_count', 0)}\n"
            f"📋 Proposals sent: {stats.get('proposals', 0)}\n"
            f"🔍 Opportunities found: {stats.get('opportunities', 0)}\n"
            f"📊 Crypto signals: {stats.get('crypto_signals', 0)}\n"
            f"🔄 Cycles completed: {stats.get('cycles', 0)}\n\n"
            f"🤖 MoneyBot is running 24/7 for you."
        )

    async def send_status(self, status: str):
        """Send bot status update."""
        if not self.enabled:
            return
        await self.send(f"🤖 *MoneyBot*: {status}")

    def should_report(self) -> bool:
        """Check if it's time for a scheduled report."""
        now = datetime.now()

        if self.last_report is None:
            return True

        if self.frequency == "hourly":
            return (now - self.last_report).total_seconds() >= 3600
        elif self.frequency == "daily":
            return (now - self.last_report).total_seconds() >= 86400

        return False

    def mark_reported(self):
        self.last_report = datetime.now()

    async def close(self):
        await self.client.aclose()
