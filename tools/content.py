"""Content generation tool — articles, prompts, ebooks, templates."""

from loguru import logger


class ContentTool:
    """Generate various types of monetizable content."""

    def __init__(self, llm_client=None):
        self.llm = llm_client

    async def generate_article(self, topic: str, keywords: list[str] = None,
                                word_count: int = 1000) -> dict:
        """Generate an SEO-optimized article."""
        kw_str = ", ".join(keywords) if keywords else topic

        prompt = f"""Write a {word_count}-word SEO article about: {topic}
Target keywords: {kw_str}

Structure:
- Compelling title with primary keyword
- Hook introduction (2-3 sentences)
- 3-5 sections with H2 headings
- Practical tips/examples
- Conclusion with CTA
- Include [AFFILIATE: product_name] placeholders where relevant

Write in an engaging, expert tone. No fluff."""

        if self.llm:
            content = await self.llm.chat(prompt)
        else:
            content = f"# {topic}\n\nGenerated article about {topic}...\n[LLM not configured]"

        return {
            "type": "article",
            "topic": topic,
            "content": content,
            "keywords": keywords or [topic],
            "word_count": len(content.split()),
        }

    async def generate_prompt_pack(self, niche: str, count: int = 20) -> dict:
        """Generate a pack of AI prompts for sale."""
        prompt = f"""Create {count} high-value AI prompts for the "{niche}" niche.

Each prompt should:
- Solve a specific problem
- Be detailed (50-100 words each)
- Include variables in [brackets] for customization
- Be usable with ChatGPT/Claude/any LLM

Format as numbered list. Make them genuinely useful — these will be sold."""

        if self.llm:
            content = await self.llm.chat(prompt)
        else:
            content = f"Prompt Pack: {niche}\n1. [Sample prompt]\n...\n[LLM not configured]"

        return {
            "type": "prompt_pack",
            "niche": niche,
            "count": count,
            "content": content,
            "suggested_price": 9.99,
        }

    async def generate_ebook_outline(self, topic: str) -> dict:
        """Generate an ebook outline + first chapter."""
        prompt = f"""Create a mini-ebook outline about: {topic}

Include:
1. Title and subtitle
2. Table of contents (5-7 chapters)
3. Full first chapter (500 words)
4. Key takeaways per chapter
5. Marketing description (for sales page)

Make it practical, actionable, and worth paying for."""

        if self.llm:
            content = await self.llm.chat(prompt)
        else:
            content = f"Ebook: {topic}\nChapter 1...\n[LLM not configured]"

        return {
            "type": "ebook",
            "topic": topic,
            "content": content,
            "suggested_price": 14.99,
        }

    async def generate_twitter_thread(self, topic: str, hook: str = "") -> dict:
        """Generate a viral Twitter thread."""
        prompt = f"""Create a viral Twitter/X thread about: {topic}
{f'Hook idea: {hook}' if hook else ''}

Requirements:
- 10-12 tweets
- First tweet = irresistible hook (no hashtags)
- Include stats/data points
- Mix of short punchy tweets and longer insight tweets
- Last tweet = CTA (follow + link)
- Add relevant emojis sparingly

Write each tweet on a new line prefixed with the tweet number."""

        if self.llm:
            content = await self.llm.chat(prompt)
        else:
            content = f"1/ Thread about {topic}...\n[LLM not configured]"

        tweets = [line.strip() for line in content.split("\n") if line.strip()]
        return {
            "type": "thread",
            "topic": topic,
            "tweets": tweets,
            "count": len(tweets),
        }
