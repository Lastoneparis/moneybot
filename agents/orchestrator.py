"""Orchestrator — Main agent loop: Observe -> Plan -> Act -> Reflect."""

import asyncio
import json
from datetime import datetime
from loguru import logger

from config.database import init_db, get_db
from config.settings import AGENT_LOOP_INTERVAL
from .llm import LLMClient
from .planner import PlannerAgent
from .executor import ExecutorAgent
from .marketer import MarketerAgent
from .accountant import AccountantAgent
from .base import AgentResult


class Orchestrator:
    """Main orchestrator that coordinates all sub-agents in an agentic loop."""

    def __init__(self, llm_provider: str = "zhipu"):
        self.llm = LLMClient(provider=llm_provider)
        self.planner = PlannerAgent(self.llm)
        self.executor = ExecutorAgent(self.llm)
        self.marketer = MarketerAgent(self.llm)
        self.accountant = AccountantAgent(self.llm)

        self.agents = {
            "planner": self.planner,
            "executor": self.executor,
            "marketer": self.marketer,
            "accountant": self.accountant,
        }

        self.running = False
        logger.info("Orchestrator initialized with agents: {}", list(self.agents.keys()))

    async def initialize(self):
        """Initialize database and resources."""
        init_db()
        logger.info("Database initialized")

    async def handle_user_message(self, user_id: int, message: str) -> str:
        """Handle an incoming user message — main entry point."""
        logger.info(f"User {user_id}: {message[:100]}")

        # Ensure user exists
        self._ensure_user(user_id)

        # Determine intent
        intent = await self._classify_intent(message)
        logger.info(f"Intent: {intent}")

        if intent == "start":
            return await self._onboard_user(user_id, message)
        elif intent == "status":
            return await self._get_status(user_id)
        elif intent == "report":
            return await self._get_revenue_report(user_id)
        elif intent == "execute":
            return await self._execute_next(user_id)
        elif intent == "help":
            return self._help_text()
        else:
            return await self._general_response(user_id, message)

    async def _classify_intent(self, message: str) -> str:
        """Classify user message intent."""
        msg = message.lower().strip()

        if any(w in msg for w in ["start", "commence", "go", "lance", "begin", "argent", "money", "revenu", "500"]):
            return "start"
        elif any(w in msg for w in ["status", "progress", "avancement", "where"]):
            return "status"
        elif any(w in msg for w in ["report", "revenue", "earnings", "gains", "combien"]):
            return "report"
        elif any(w in msg for w in ["next", "execute", "run", "do", "suivant"]):
            return "execute"
        elif any(w in msg for w in ["help", "aide", "?", "how"]):
            return "help"
        else:
            return "general"

    async def _onboard_user(self, user_id: int, message: str) -> str:
        """Full onboarding flow: analyze -> strategy -> plan."""
        responses = []

        # Step 1: Analyze profile
        responses.append("🔍 Analyzing your profile...")
        analysis = await self.planner.execute(
            {"action": "analyze", "user_input": message}, user_id
        )

        if analysis.success:
            data = analysis.data
            responses.append(
                f"📊 Profile analyzed:\n"
                f"  Skills: {', '.join(data.get('skills', ['general']))}\n"
                f"  Revenue goal: {data.get('revenue_goal_monthly', 500)}€/month\n"
                f"  Recommended: {', '.join(data.get('recommended_strategies', []))}"
            )

        # Step 2: Select strategy
        strategy = await self.planner.execute({"action": "select_strategy"}, user_id)
        if strategy.success:
            s = strategy.data.get("strategy_details", {})
            responses.append(
                f"\n🎯 Strategy selected: **{s.get('name', 'Content Monetization')}**\n"
                f"  {s.get('description', '')}\n"
                f"  Time to revenue: {s.get('time_to_revenue', '1-7 days')}\n"
                f"  Potential: {s.get('potential_monthly', '200-2000€')}/month"
            )

        # Step 3: Create plan
        plan = await self.planner.execute({"action": "create_plan"}, user_id)
        if plan.success:
            p = plan.data
            steps_summary = []
            for step in p.get("steps", [])[:3]:
                day = step.get("day", "?")
                tasks = [t.get("action", "?") for t in step.get("tasks", [])]
                steps_summary.append(f"  Day {day}: {', '.join(tasks)}")

            responses.append(
                f"\n📋 Plan ready: **{p.get('plan_name', 'MoneyBot Plan')}**\n"
                + "\n".join(steps_summary)
                + "\n\n💡 Type 'execute' or 'next' to start executing the plan!"
            )

        return "\n".join(responses)

    async def _execute_next(self, user_id: int) -> str:
        """Execute the next step in the user's plan."""
        plan_json = self.planner.recall(user_id, "action_plan")
        if not plan_json:
            return "❌ No plan found. Send me your revenue goal first! (e.g., 'Generate 500€/month')"

        plan = json.loads(plan_json)
        current_step_idx = int(self.planner.recall(user_id, "current_step") or "0")
        steps = plan.get("steps", [])

        if current_step_idx >= len(steps):
            return "✅ All plan steps completed! Type 'report' to see your revenue."

        step = steps[current_step_idx]
        results = []

        for task in step.get("tasks", []):
            agent_name = task.get("agent", "executor")
            agent = self.agents.get(agent_name, self.executor)
            result = await agent.execute(task, user_id)

            status = "✅" if result.success else "❌"
            results.append(f"{status} [{agent_name}] {task.get('action', '?')}: Done")

        # Advance step
        self.planner.save_memory(user_id, "current_step", str(current_step_idx + 1), "progress")

        remaining = len(steps) - current_step_idx - 1
        return (
            f"📍 Day {step.get('day', '?')} executed:\n"
            + "\n".join(results)
            + f"\n\n🔄 {remaining} steps remaining. Type 'next' to continue."
        )

    async def _get_status(self, user_id: int) -> str:
        """Get current progress status."""
        plan_json = self.planner.recall(user_id, "action_plan")
        current_step = int(self.planner.recall(user_id, "current_step") or "0")
        strategy_json = self.planner.recall(user_id, "selected_strategy")

        balance = await self.accountant.execute({"action": "get_balance"}, user_id)
        bal = balance.data if balance.success else {}

        strategy = json.loads(strategy_json) if strategy_json else {}
        plan = json.loads(plan_json) if plan_json else {}
        total_steps = len(plan.get("steps", []))

        return (
            f"📊 **MoneyBot Status**\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"Strategy: {strategy.get('strategy_details', {}).get('name', 'Not set')}\n"
            f"Progress: Step {current_step}/{total_steps}\n"
            f"Revenue: €{bal.get('total_revenue', 0):.2f}\n"
            f"Transactions: {bal.get('total_transactions', 0)}\n"
            f"Weekly: €{bal.get('weekly_revenue', 0):.2f}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"Type 'next' to execute next step"
        )

    async def _get_revenue_report(self, user_id: int) -> str:
        """Get revenue report."""
        report = await self.accountant.execute(
            {"action": "get_report", "period": "week"}, user_id
        )

        if not report.success:
            return "❌ Could not generate report."

        r = report.data
        lines = [
            f"💰 **Revenue Report (Weekly)**",
            f"━━━━━━━━━━━━━━━━━━",
            f"Total Revenue: €{r.get('total_revenue', 0):.2f}",
            f"Your Share (85%): €{r.get('total_user_share', 0):.2f}",
            f"Creator Share (15%): €{r.get('total_creator_share', 0):.2f}",
            f"",
        ]

        for source in r.get("sources", []):
            lines.append(f"  📌 {source['source']}: €{source['total']:.2f} ({source['count']} tx)")

        if not r.get("sources"):
            lines.append("  No transactions yet. Execute your plan to start earning!")

        return "\n".join(lines)

    async def _general_response(self, user_id: int, message: str) -> str:
        """Handle general messages with LLM."""
        prompt = f"""You are MoneyBot, an autonomous revenue generation agent.
The user said: "{message}"

Respond helpfully. If they seem to want to start earning, suggest they tell you their revenue goal.
Keep it short, friendly, and actionable."""

        response = await self.llm.chat(prompt)
        return response

    def _help_text(self) -> str:
        return (
            "🤖 **MoneyBot — Commands**\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "💬 Tell me your goal → 'Generate 500€/month passively'\n"
            "▶️ 'next' / 'execute' → Execute next plan step\n"
            "📊 'status' → See current progress\n"
            "💰 'report' → Revenue report\n"
            "❓ 'help' → This message\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "MoneyBot works 24/7 for you. 85% revenue is yours, 15% goes to the creator."
        )

    def _ensure_user(self, user_id: int):
        """Ensure user exists in database."""
        db = get_db()
        existing = db.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
        if not existing:
            db.execute("INSERT INTO users (id) VALUES (?)", (user_id,))
            db.commit()
        db.close()

    async def run_autonomous_loop(self):
        """Run the autonomous agent loop (background processing)."""
        self.running = True
        logger.info("Starting autonomous loop (interval: {}s)", AGENT_LOOP_INTERVAL)

        while self.running:
            try:
                await self._autonomous_cycle()
            except Exception as e:
                logger.error(f"Autonomous loop error: {e}")

            await asyncio.sleep(AGENT_LOOP_INTERVAL)

    async def _autonomous_cycle(self):
        """One cycle of autonomous work."""
        db = get_db()
        users = db.execute("SELECT id FROM users WHERE strategy IS NOT NULL").fetchall()
        db.close()

        for user in users:
            user_id = user["id"]
            plan_json = self.planner.recall(user_id, "action_plan")
            if not plan_json:
                continue

            current_step = int(self.planner.recall(user_id, "current_step") or "0")
            plan = json.loads(plan_json)

            if current_step < len(plan.get("steps", [])):
                logger.info(f"Auto-executing step {current_step} for user {user_id}")
                await self._execute_next(user_id)

    async def shutdown(self):
        """Graceful shutdown."""
        self.running = False
        await self.llm.close()
        logger.info("Orchestrator shut down")


async def main():
    """Entry point for standalone execution."""
    orchestrator = Orchestrator()
    await orchestrator.initialize()

    logger.info("MoneyBot Orchestrator running. Starting autonomous loop...")
    await orchestrator.run_autonomous_loop()


if __name__ == "__main__":
    asyncio.run(main())
