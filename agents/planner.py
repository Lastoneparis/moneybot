"""PlannerAgent — Analyzes user profile and selects revenue strategy."""

import json
from .base import BaseAgent, AgentResult


STRATEGIES = {
    "content_monetization": {
        "name": "Content Auto-Monetization",
        "description": "Generate SEO articles, prompt packs, threads with affiliate links",
        "difficulty": "easy",
        "time_to_revenue": "1-7 days",
        "potential_monthly": "200-2000€",
        "requirements": ["writing_skill", "social_media"],
    },
    "digital_products": {
        "name": "Digital Products",
        "description": "Create and sell templates, ebooks, mini-courses",
        "difficulty": "medium",
        "time_to_revenue": "3-14 days",
        "potential_monthly": "500-5000€",
        "requirements": ["domain_expertise"],
    },
    "arbitrage": {
        "name": "Opportunity Arbitrage",
        "description": "Monitor deals, resell products, price arbitrage",
        "difficulty": "medium",
        "time_to_revenue": "1-3 days",
        "potential_monthly": "300-3000€",
        "requirements": ["capital_small"],
    },
    "freelance_automation": {
        "name": "Freelance Automation",
        "description": "Auto-respond to Upwork/Fiverr gigs with AI-generated proposals",
        "difficulty": "easy",
        "time_to_revenue": "3-7 days",
        "potential_monthly": "500-5000€",
        "requirements": ["skill_marketable"],
    },
}


class PlannerAgent(BaseAgent):
    name = "planner"
    description = "Analyzes user profile and selects the best revenue generation strategy"

    async def execute(self, task: dict, user_id: int) -> AgentResult:
        """Analyze user and create a revenue plan."""
        action = task.get("action", "analyze")

        if action == "analyze":
            return await self._analyze_profile(task, user_id)
        elif action == "select_strategy":
            return await self._select_strategy(task, user_id)
        elif action == "create_plan":
            return await self._create_plan(task, user_id)
        else:
            return AgentResult(success=False, error=f"Unknown action: {action}")

    async def _analyze_profile(self, task: dict, user_id: int) -> AgentResult:
        """Analyze user profile to determine best strategy."""
        user_input = task.get("user_input", "")

        prompt = f"""Analyze this user's profile for revenue generation potential.

User says: "{user_input}"

Based on this, determine:
1. Their skills and expertise level
2. Available time per week
3. Initial budget (if any)
4. Risk tolerance
5. Revenue goal

Respond as JSON:
{{
    "skills": ["list of skills"],
    "time_weekly_hours": number,
    "budget_eur": number,
    "risk_tolerance": "low/medium/high",
    "revenue_goal_monthly": number,
    "recommended_strategies": ["strategy_key1", "strategy_key2"],
    "reasoning": "why these strategies"
}}"""

        response = await self.think(prompt)
        self.log_task(user_id, "analyze_profile", task, response, "completed")

        try:
            analysis = json.loads(response)
        except json.JSONDecodeError:
            analysis = {
                "skills": ["general"],
                "time_weekly_hours": 10,
                "budget_eur": 0,
                "risk_tolerance": "low",
                "revenue_goal_monthly": 500,
                "recommended_strategies": ["content_monetization", "freelance_automation"],
                "reasoning": "Default safe strategy for new users",
            }

        self.save_memory(user_id, "profile_analysis", json.dumps(analysis), "profile")
        return AgentResult(
            success=True,
            data=analysis,
            next_action="select_strategy"
        )

    async def _select_strategy(self, task: dict, user_id: int) -> AgentResult:
        """Select the best strategy based on analysis."""
        analysis_json = self.recall(user_id, "profile_analysis")
        analysis = json.loads(analysis_json) if analysis_json else {}

        recommended = analysis.get("recommended_strategies", ["content_monetization"])
        selected = recommended[0] if recommended else "content_monetization"
        strategy = STRATEGIES.get(selected, STRATEGIES["content_monetization"])

        result = {
            "selected_strategy": selected,
            "strategy_details": strategy,
            "user_analysis": analysis,
        }

        self.save_memory(user_id, "selected_strategy", json.dumps(result), "strategy")
        self.log_task(user_id, "select_strategy", task, result, "completed")

        return AgentResult(success=True, data=result, next_action="create_plan")

    async def _create_plan(self, task: dict, user_id: int) -> AgentResult:
        """Create a detailed action plan."""
        strategy_json = self.recall(user_id, "selected_strategy")
        strategy = json.loads(strategy_json) if strategy_json else {}

        selected = strategy.get("selected_strategy", "content_monetization")

        prompt = f"""Create a detailed 7-day action plan for the "{selected}" strategy.

Strategy details: {json.dumps(strategy.get('strategy_details', {}))}
User analysis: {json.dumps(strategy.get('user_analysis', {}))}

Create a step-by-step plan as JSON:
{{
    "plan_name": "string",
    "total_days": 7,
    "steps": [
        {{
            "day": 1,
            "tasks": [
                {{
                    "agent": "executor|marketer|accountant",
                    "action": "specific action",
                    "details": "what exactly to do",
                    "expected_output": "what we expect"
                }}
            ]
        }}
    ],
    "revenue_milestones": [
        {{"day": 3, "expected_eur": 10}},
        {{"day": 7, "expected_eur": 50}}
    ]
}}"""

        response = await self.think(prompt)
        self.log_task(user_id, "create_plan", task, response, "completed")

        try:
            plan = json.loads(response)
        except json.JSONDecodeError:
            plan = self._default_plan(selected)

        self.save_memory(user_id, "action_plan", json.dumps(plan), "plan")
        return AgentResult(success=True, data=plan)

    def _default_plan(self, strategy: str) -> dict:
        """Fallback plan if LLM fails."""
        return {
            "plan_name": f"MoneyBot {strategy} Plan",
            "total_days": 7,
            "steps": [
                {
                    "day": 1,
                    "tasks": [
                        {"agent": "executor", "action": "research_niche",
                         "details": "Research top niches for content monetization",
                         "expected_output": "List of 5 profitable niches"},
                        {"agent": "executor", "action": "create_content",
                         "details": "Generate first batch of 3 articles",
                         "expected_output": "3 SEO-optimized articles"},
                    ]
                },
                {
                    "day": 2,
                    "tasks": [
                        {"agent": "marketer", "action": "post_content",
                         "details": "Publish articles on Medium + Twitter threads",
                         "expected_output": "Published URLs"},
                        {"agent": "marketer", "action": "add_affiliates",
                         "details": "Insert affiliate links into content",
                         "expected_output": "Affiliate links active"},
                    ]
                },
                {
                    "day": 3,
                    "tasks": [
                        {"agent": "accountant", "action": "track_revenue",
                         "details": "Check for first conversions",
                         "expected_output": "Revenue report"},
                    ]
                },
            ],
            "revenue_milestones": [
                {"day": 3, "expected_eur": 10},
                {"day": 7, "expected_eur": 50},
            ]
        }
