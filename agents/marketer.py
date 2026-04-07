"""MarketerAgent — Handles content distribution, social media posting, affiliate management."""

import json
from .base import BaseAgent, AgentResult


class MarketerAgent(BaseAgent):
    name = "marketer"
    description = "Distributes content, manages social media posting, handles affiliates and SEO"

    def __init__(self, llm_client=None, tools=None):
        super().__init__(llm_client)
        self.tools = tools or {}

    async def execute(self, task: dict, user_id: int) -> AgentResult:
        action = task.get("action", "")

        handlers = {
            "post_content": self._post_content,
            "create_thread": self._create_thread,
            "add_affiliates": self._add_affiliates,
            "optimize_seo": self._optimize_seo,
            "analyze_performance": self._analyze_performance,
        }

        handler = handlers.get(action)
        if not handler:
            return AgentResult(success=False, error=f"Unknown action: {action}")

        return await handler(task, user_id)

    async def _post_content(self, task: dict, user_id: int) -> AgentResult:
        """Post content to social platforms."""
        platform = task.get("platform", "twitter")
        content = task.get("content", "")
        title = task.get("title", "")

        if platform == "twitter":
            twitter_tool = self.tools.get("twitter")
            if twitter_tool:
                result = await twitter_tool.post(content[:280])
                self.log_task(user_id, "post_twitter", task, result, "completed")
                return AgentResult(success=True, data={"platform": "twitter", "posted": True, "result": result})

        # Simulate posting for demo
        result = {
            "platform": platform,
            "title": title,
            "posted": True,
            "url": f"https://{platform}.com/moneybot/{user_id}/post",
            "simulated": True,
        }

        from config.database import get_db
        db = get_db()
        db.execute(
            """UPDATE content SET status = 'published', url = ?
               WHERE user_id = ? AND title = ? AND status = 'ready'""",
            (result["url"], user_id, title)
        )
        db.commit()
        db.close()

        self.log_task(user_id, "post_content", task, result, "completed")
        return AgentResult(success=True, data=result)

    async def _create_thread(self, task: dict, user_id: int) -> AgentResult:
        """Create a Twitter/X thread from content."""
        topic = task.get("topic", "")
        source_content = task.get("source_content", "")

        prompt = f"""Create a viral Twitter/X thread about: "{topic}"

Source material: {source_content[:500]}

Requirements:
- 10-15 tweets
- Hook tweet must be attention-grabbing
- Include data/stats where possible
- Last tweet = CTA (link to product/article)
- Use line breaks for readability

Respond as JSON:
{{
    "tweets": ["tweet1", "tweet2", ...],
    "estimated_engagement": "string",
    "best_posting_time": "string"
}}"""

        response = await self.think(prompt)
        self.log_task(user_id, "create_thread", task, response, "completed")

        try:
            thread = json.loads(response)
        except json.JSONDecodeError:
            thread = {
                "tweets": [
                    f"🧵 Thread: Everything you need to know about {topic}",
                    "1/ Let me break this down for you...",
                    f"2/ The key insight about {topic} is...",
                    "3/ Here's what most people get wrong...",
                    "10/ If you found this valuable, follow for more + check the link below 👇",
                ],
                "estimated_engagement": "500-2000 impressions",
                "best_posting_time": "9am or 6pm UTC",
            }

        return AgentResult(success=True, data=thread)

    async def _add_affiliates(self, task: dict, user_id: int) -> AgentResult:
        """Insert affiliate links into content."""
        content = task.get("content", "")
        affiliate_slots = task.get("affiliate_slots", [])

        # Map products to affiliate links
        affiliate_links = {}
        for product in affiliate_slots:
            affiliate_links[product] = f"https://amzn.to/moneybot_{product.replace(' ', '_').lower()}"

        # Replace slots in content
        modified_content = content
        for product, link in affiliate_links.items():
            modified_content = modified_content.replace(
                f"[AFFILIATE_LINK: {product}]",
                f"[{product}]({link})"
            )

        result = {
            "original_slots": affiliate_slots,
            "links_inserted": affiliate_links,
            "content_modified": True,
        }

        self.log_task(user_id, "add_affiliates", task, result, "completed")
        return AgentResult(success=True, data=result)

    async def _optimize_seo(self, task: dict, user_id: int) -> AgentResult:
        """Optimize content for SEO."""
        content = task.get("content", "")
        keywords = task.get("keywords", [])

        prompt = f"""Optimize this content for SEO.

Keywords to target: {', '.join(keywords)}

Current content (first 500 chars): {content[:500]}

Provide:
1. Optimized title (with primary keyword)
2. Meta description (155 chars max)
3. Suggested H2/H3 headings
4. Internal linking suggestions
5. Keyword density analysis

Respond as JSON."""

        response = await self.think(prompt)
        self.log_task(user_id, "optimize_seo", task, response, "completed")
        return AgentResult(success=True, data=response)

    async def _analyze_performance(self, task: dict, user_id: int) -> AgentResult:
        """Analyze content performance across platforms."""
        from config.database import get_db
        db = get_db()
        published = db.execute(
            "SELECT * FROM content WHERE user_id = ? AND status = 'published'",
            (user_id,)
        ).fetchall()
        db.close()

        result = {
            "total_published": len(published),
            "platforms": {},
        }

        for item in published:
            platform = item["platform"] or "unknown"
            if platform not in result["platforms"]:
                result["platforms"][platform] = {"count": 0, "revenue": 0}
            result["platforms"][platform]["count"] += 1
            result["platforms"][platform]["revenue"] += item["revenue"] or 0

        self.log_task(user_id, "analyze_performance", task, result, "completed")
        return AgentResult(success=True, data=result)
