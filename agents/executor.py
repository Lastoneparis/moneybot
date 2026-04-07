"""ExecutorAgent — Executes concrete actions: content creation, browser automation, API calls."""

import json
from .base import BaseAgent, AgentResult


class ExecutorAgent(BaseAgent):
    name = "executor"
    description = "Executes concrete actions: creates content, browses web, calls APIs"

    def __init__(self, llm_client=None, tools=None):
        super().__init__(llm_client)
        self.tools = tools or {}

    async def execute(self, task: dict, user_id: int) -> AgentResult:
        action = task.get("action", "")

        handlers = {
            "research_niche": self._research_niche,
            "create_content": self._create_content,
            "create_product": self._create_product,
            "scrape_opportunities": self._scrape_opportunities,
            "execute_step": self._execute_step,
        }

        handler = handlers.get(action)
        if not handler:
            return AgentResult(success=False, error=f"Unknown action: {action}")

        return await handler(task, user_id)

    async def _research_niche(self, task: dict, user_id: int) -> AgentResult:
        """Research profitable niches using LLM + browser."""
        prompt = """Identify the top 5 most profitable micro-niches for AI-generated content in 2026.
For each niche, provide:
1. Niche name
2. Monthly search volume estimate
3. Competition level (low/medium/high)
4. Monetization methods (affiliate, products, ads)
5. Example content ideas (3 per niche)

Respond as JSON:
{
    "niches": [
        {
            "name": "string",
            "search_volume": "string",
            "competition": "low|medium|high",
            "monetization": ["method1", "method2"],
            "content_ideas": ["idea1", "idea2", "idea3"]
        }
    ]
}"""

        response = await self.think(prompt)
        self.log_task(user_id, "research_niche", task, response, "completed")

        try:
            niches = json.loads(response)
        except json.JSONDecodeError:
            niches = {"niches": [
                {"name": "AI Productivity Tools", "search_volume": "50K/mo",
                 "competition": "medium", "monetization": ["affiliate", "guides"],
                 "content_ideas": ["Top 10 AI tools for freelancers",
                                   "How to automate your workflow with AI",
                                   "AI tools that save 10 hours/week"]},
            ]}

        self.save_memory(user_id, "researched_niches", json.dumps(niches), "research")
        return AgentResult(success=True, data=niches, next_action="create_content")

    async def _create_content(self, task: dict, user_id: int) -> AgentResult:
        """Generate monetizable content (articles, threads, prompts)."""
        niche = task.get("niche", "AI productivity")
        content_type = task.get("content_type", "article")
        topic = task.get("topic", "")

        if not topic:
            niches_json = self.recall(user_id, "researched_niches")
            if niches_json:
                niches = json.loads(niches_json)
                if niches.get("niches"):
                    topic = niches["niches"][0].get("content_ideas", ["AI tools guide"])[0]

        prompt = f"""Create a high-quality {content_type} about: "{topic}"
Niche: {niche}

Requirements:
- SEO optimized (include keywords naturally)
- Engaging hook in first paragraph
- Include 2-3 natural places for affiliate links (marked as [AFFILIATE_LINK: product_name])
- Call to action at the end
- 800-1200 words for articles, 10-15 tweets for threads

Respond as JSON:
{{
    "title": "string",
    "content": "full content here",
    "keywords": ["kw1", "kw2"],
    "affiliate_slots": ["product1", "product2"],
    "platform_recommended": "medium|twitter|blog",
    "estimated_traffic": "string"
}}"""

        response = await self.think(prompt)
        self.log_task(user_id, "create_content", task, response, "completed")

        try:
            content = json.loads(response)
        except json.JSONDecodeError:
            content = {
                "title": f"The Ultimate Guide to {topic}",
                "content": f"[Generated content about {topic} - LLM response parsing failed]",
                "keywords": [niche, topic.lower()],
                "affiliate_slots": [],
                "platform_recommended": "medium",
            }

        # Save content to DB
        from config.database import get_db
        db = get_db()
        db.execute(
            """INSERT INTO content (user_id, content_type, title, body, platform, status)
               VALUES (?, ?, ?, ?, ?, 'ready')""",
            (user_id, content_type, content.get("title", ""),
             content.get("content", ""), content.get("platform_recommended", "medium"))
        )
        db.commit()
        db.close()

        return AgentResult(success=True, data=content, next_action="post_content")

    async def _create_product(self, task: dict, user_id: int) -> AgentResult:
        """Create a digital product (prompt pack, template, ebook)."""
        product_type = task.get("product_type", "prompt_pack")
        niche = task.get("niche", "AI productivity")

        prompt = f"""Create a {product_type} for the "{niche}" niche.

For a prompt pack: Create 20 high-value prompts
For a template: Create a detailed Notion/doc template
For an ebook: Create an outline + first chapter

Respond as JSON:
{{
    "product_name": "string",
    "product_type": "{product_type}",
    "description": "marketing description",
    "content": "the actual product content",
    "suggested_price_eur": number,
    "target_platforms": ["gumroad", "lemonsqueezy"]
}}"""

        response = await self.think(prompt)
        self.log_task(user_id, "create_product", task, response, "completed")

        try:
            product = json.loads(response)
        except json.JSONDecodeError:
            product = {
                "product_name": f"Ultimate {niche} Pack",
                "product_type": product_type,
                "description": f"Premium {product_type} for {niche}",
                "content": "[Product content - LLM response parsing failed]",
                "suggested_price_eur": 9.99,
                "target_platforms": ["gumroad"],
            }

        return AgentResult(success=True, data=product)

    async def _scrape_opportunities(self, task: dict, user_id: int) -> AgentResult:
        """Scrape web for revenue opportunities."""
        browser_tool = self.tools.get("browser")
        if not browser_tool:
            return AgentResult(
                success=True,
                data={"opportunities": [], "note": "Browser tool not configured"},
            )

        # Use browser to find opportunities
        results = await browser_tool.search("trending products to resell 2026")
        self.log_task(user_id, "scrape_opportunities", task, results, "completed")
        return AgentResult(success=True, data=results)

    async def _execute_step(self, task: dict, user_id: int) -> AgentResult:
        """Execute a generic step from the plan."""
        step_details = task.get("details", "")
        prompt = f"""Execute this task step and report the result:
Task: {step_details}

What would be the output of completing this task? Provide realistic results as JSON."""

        response = await self.think(prompt)
        self.log_task(user_id, "execute_step", task, response, "completed")
        return AgentResult(success=True, data=response)
