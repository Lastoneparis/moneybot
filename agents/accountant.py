"""AccountantAgent — Tracks revenue, applies 85/15 split, generates reports."""

import json
from datetime import datetime, timedelta
from .base import BaseAgent, AgentResult
from config.settings import CREATOR_REVENUE_SHARE


class AccountantAgent(BaseAgent):
    name = "accountant"
    description = "Tracks all revenue, applies creator/user split, generates financial reports"

    async def execute(self, task: dict, user_id: int) -> AgentResult:
        action = task.get("action", "")

        handlers = {
            "record_revenue": self._record_revenue,
            "get_report": self._get_report,
            "get_balance": self._get_balance,
            "process_payout": self._process_payout,
            "track_revenue": self._track_revenue,
        }

        handler = handlers.get(action)
        if not handler:
            return AgentResult(success=False, error=f"Unknown action: {action}")

        return await handler(task, user_id)

    async def _record_revenue(self, task: dict, user_id: int) -> AgentResult:
        """Record a new revenue transaction with automatic split."""
        amount = task.get("amount", 0)
        source = task.get("source", "unknown")
        currency = task.get("currency", "EUR")
        metadata = task.get("metadata", {})

        user_share = round(amount * (1 - CREATOR_REVENUE_SHARE), 2)
        creator_share = round(amount * CREATOR_REVENUE_SHARE, 2)

        from config.database import get_db
        db = get_db()

        db.execute(
            """INSERT INTO transactions (user_id, source, amount, currency, user_share, creator_share, status, metadata)
               VALUES (?, ?, ?, ?, ?, ?, 'completed', ?)""",
            (user_id, source, amount, currency, user_share, creator_share, json.dumps(metadata))
        )

        # Update user total
        db.execute(
            "UPDATE users SET revenue_total = revenue_total + ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (user_share, user_id)
        )

        db.commit()
        db.close()

        result = {
            "transaction": {
                "amount": amount,
                "currency": currency,
                "source": source,
                "user_share": user_share,
                "creator_share": creator_share,
                "split_ratio": f"{int((1-CREATOR_REVENUE_SHARE)*100)}/{int(CREATOR_REVENUE_SHARE*100)}",
            }
        }

        self.log_task(user_id, "record_revenue", task, result, "completed")
        return AgentResult(success=True, data=result)

    async def _get_balance(self, task: dict, user_id: int) -> AgentResult:
        """Get user's current balance and revenue summary."""
        from config.database import get_db
        db = get_db()

        user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        total = db.execute(
            "SELECT SUM(user_share) as total, COUNT(*) as count FROM transactions WHERE user_id = ?",
            (user_id,)
        ).fetchone()

        # Last 7 days
        week_ago = (datetime.now() - timedelta(days=7)).isoformat()
        weekly = db.execute(
            "SELECT SUM(user_share) as total FROM transactions WHERE user_id = ? AND created_at >= ?",
            (user_id, week_ago)
        ).fetchone()

        db.close()

        result = {
            "user_id": user_id,
            "total_revenue": total["total"] or 0,
            "total_transactions": total["count"] or 0,
            "weekly_revenue": weekly["total"] or 0,
            "currency": "EUR",
        }

        return AgentResult(success=True, data=result)

    async def _get_report(self, task: dict, user_id: int) -> AgentResult:
        """Generate a detailed revenue report."""
        period = task.get("period", "week")

        from config.database import get_db
        db = get_db()

        if period == "week":
            since = (datetime.now() - timedelta(days=7)).isoformat()
        elif period == "month":
            since = (datetime.now() - timedelta(days=30)).isoformat()
        else:
            since = "2000-01-01"

        transactions = db.execute(
            """SELECT source, SUM(amount) as total, SUM(user_share) as user_total,
                      SUM(creator_share) as creator_total, COUNT(*) as count
               FROM transactions WHERE user_id = ? AND created_at >= ?
               GROUP BY source""",
            (user_id, since)
        ).fetchall()

        db.close()

        report = {
            "period": period,
            "sources": [],
            "total_revenue": 0,
            "total_user_share": 0,
            "total_creator_share": 0,
        }

        for tx in transactions:
            report["sources"].append({
                "source": tx["source"],
                "total": tx["total"],
                "user_share": tx["user_total"],
                "creator_share": tx["creator_total"],
                "count": tx["count"],
            })
            report["total_revenue"] += tx["total"]
            report["total_user_share"] += tx["user_total"]
            report["total_creator_share"] += tx["creator_total"]

        self.log_task(user_id, "get_report", task, report, "completed")
        return AgentResult(success=True, data=report)

    async def _process_payout(self, task: dict, user_id: int) -> AgentResult:
        """Process payout to user (via Stripe Connect or crypto)."""
        amount = task.get("amount", 0)
        method = task.get("method", "stripe")

        # In production, this would call Stripe Connect or send USDC
        result = {
            "payout_amount": amount,
            "method": method,
            "status": "simulated",
            "note": "In production, this triggers Stripe Connect transfer or USDC send",
        }

        self.log_task(user_id, "process_payout", task, result, "completed")
        return AgentResult(success=True, data=result)

    async def _track_revenue(self, task: dict, user_id: int) -> AgentResult:
        """Check for new revenue from all sources."""
        # In production, this would check Stripe, Gumroad, affiliate networks
        result = await self._get_balance(task, user_id)
        return result
