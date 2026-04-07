#!/usr/bin/env python3
"""OpportunityScanner — Continuously scans the internet for money-making opportunities.

Sources:
1. Freelance: Fiverr, Upwork, Freelancer (gig scraping + auto-proposals)
2. Crypto: Price arbitrage, new token launches, DeFi yields
3. Content: Trending topics → auto-generate monetizable content
4. Products: Market gaps → auto-create digital products → Stripe
5. Arbitrage: Price differences across platforms
"""

import asyncio
import json
import re
import os
import sys
import subprocess
import time
from datetime import datetime
from pathlib import Path
from dataclasses import dataclass

import httpx
from bs4 import BeautifulSoup
from loguru import logger

sys.path.insert(0, str(Path(__file__).parent.parent))
from config.database import get_db

CLAUDE_PATH = "/Users/HUGOMORICEAU/.local/bin/claude"


@dataclass
class Opportunity:
    source: str          # fiverr, upwork, crypto, content, arbitrage
    title: str
    description: str
    estimated_value: float
    url: str
    action_type: str     # apply, trade, create, publish
    metadata: dict = None

    def __post_init__(self):
        self.metadata = self.metadata or {}


class OpportunityScanner:
    """Scans multiple sources for money-making opportunities."""

    def __init__(self):
        self.client = httpx.AsyncClient(
            timeout=20,
            headers={
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
            },
            follow_redirects=True,
        )
        self.opportunities: list[Opportunity] = []
        self.skills = [
            "python", "javascript", "web scraping", "data analysis",
            "AI", "chatbot", "automation", "API integration",
            "content writing", "SEO", "blockchain", "smart contracts",
        ]

    async def scan_all(self) -> list[Opportunity]:
        """Run all scanners in parallel."""
        results = await asyncio.gather(
            self.scan_freelance_rss(),
            self.scan_crypto_opportunities(),
            self.scan_trending_content(),
            self.scan_gig_platforms(),
            return_exceptions=True,
        )

        self.opportunities = []
        for result in results:
            if isinstance(result, list):
                self.opportunities.extend(result)
            elif isinstance(result, Exception):
                logger.warning(f"Scanner error: {result}")

        # Save to DB
        self._save_opportunities()
        return self.opportunities

    # ─── Freelance Scanning ────────────────────────────────────────────

    async def scan_freelance_rss(self) -> list[Opportunity]:
        """Scan freelance RSS feeds for relevant gigs."""
        opps = []

        # Upwork RSS feeds for different categories
        feeds = [
            ("https://www.upwork.com/ab/feed/jobs/rss?q=python+automation&sort=recency&paging=0%3B10", "upwork"),
            ("https://www.upwork.com/ab/feed/jobs/rss?q=AI+chatbot&sort=recency&paging=0%3B10", "upwork"),
            ("https://www.upwork.com/ab/feed/jobs/rss?q=web+scraping&sort=recency&paging=0%3B10", "upwork"),
            ("https://www.upwork.com/ab/feed/jobs/rss?q=blockchain+smart+contract&sort=recency&paging=0%3B10", "upwork"),
        ]

        for feed_url, source in feeds:
            try:
                resp = await self.client.get(feed_url)
                if resp.status_code == 200:
                    soup = BeautifulSoup(resp.text, "html.parser")
                    items = soup.find_all("item")
                    for item in items[:5]:
                        title = item.find("title")
                        desc = item.find("description")
                        link = item.find("link")
                        if title and link:
                            # Extract budget from description
                            budget = self._extract_budget(desc.text if desc else "")
                            opps.append(Opportunity(
                                source=source,
                                title=title.text.strip(),
                                description=(desc.text[:300] if desc else ""),
                                estimated_value=budget,
                                url=link.text.strip() if link.text else "",
                                action_type="apply",
                            ))
            except Exception as e:
                logger.debug(f"Feed error {source}: {e}")

        logger.info(f"Freelance RSS: found {len(opps)} opportunities")
        return opps

    async def scan_gig_platforms(self) -> list[Opportunity]:
        """Scan gig platforms for quick jobs."""
        opps = []

        # Search for AI/automation gigs on various platforms
        search_queries = [
            "python automation script",
            "AI chatbot development",
            "data scraping project",
            "smart contract audit",
            "API integration",
        ]

        for query in search_queries:
            try:
                # Use a job aggregator API
                resp = await self.client.get(
                    "https://remotive.com/api/remote-jobs",
                    params={"search": query, "limit": 5}
                )
                if resp.status_code == 200:
                    data = resp.json()
                    for job in data.get("jobs", [])[:3]:
                        salary = job.get("salary", "")
                        value = self._parse_salary(salary)
                        opps.append(Opportunity(
                            source="remotive",
                            title=job.get("title", ""),
                            description=job.get("description", "")[:300],
                            estimated_value=value,
                            url=job.get("url", ""),
                            action_type="apply",
                            metadata={"company": job.get("company_name", "")},
                        ))
            except Exception as e:
                logger.debug(f"Gig platform error: {e}")

        logger.info(f"Gig platforms: found {len(opps)} opportunities")
        return opps

    # ─── Crypto Scanning ──────────────────────────────────────────────

    async def scan_crypto_opportunities(self) -> list[Opportunity]:
        """Scan for crypto arbitrage and yield opportunities."""
        opps = []

        # 1. Check CEX price differences (CoinGecko)
        try:
            resp = await self.client.get(
                "https://api.coingecko.com/api/v3/simple/price",
                params={
                    "ids": "bitcoin,ethereum,solana,dogecoin,cardano",
                    "vs_currencies": "usd,eur",
                    "include_24hr_change": "true",
                }
            )
            if resp.status_code == 200:
                prices = resp.json()
                for coin, data in prices.items():
                    change = data.get("usd_24h_change", 0)
                    price_usd = data.get("usd", 0)
                    price_eur = data.get("eur", 0)

                    # Detect big movers (>5% in 24h) — trading opportunity
                    if abs(change) > 5:
                        direction = "📈 PUMP" if change > 0 else "📉 DIP"
                        opps.append(Opportunity(
                            source="crypto",
                            title=f"{direction} {coin.upper()} {change:+.1f}% in 24h",
                            description=f"{coin.upper()} is at ${price_usd:,.2f} (€{price_eur:,.2f}). "
                                       f"24h change: {change:+.1f}%. Consider {'taking profit' if change > 0 else 'buying the dip'}.",
                            estimated_value=abs(change) * 10,  # rough signal strength
                            url=f"https://www.coingecko.com/en/coins/{coin}",
                            action_type="trade",
                            metadata={"price_usd": price_usd, "change_24h": change},
                        ))

                    # EUR/USD spread arbitrage check
                    implied_rate = price_usd / price_eur if price_eur > 0 else 0
                    if implied_rate > 0:
                        opps.append(Opportunity(
                            source="crypto_arb",
                            title=f"{coin.upper()} EUR/USD implied rate: {implied_rate:.4f}",
                            description=f"Cross-currency rate via {coin}: {implied_rate:.4f}. Compare with forex rate for arbitrage.",
                            estimated_value=0,
                            url=f"https://www.coingecko.com/en/coins/{coin}",
                            action_type="analyze",
                            metadata={"implied_rate": implied_rate},
                        ))
        except Exception as e:
            logger.debug(f"Crypto price error: {e}")

        # 2. Check DeFi yields (DeFiLlama)
        try:
            resp = await self.client.get("https://yields.llama.fi/pools")
            if resp.status_code == 200:
                pools = resp.json().get("data", [])
                # Find high-yield stable pools (>10% APY, TVL > $1M)
                for pool in pools:
                    apy = pool.get("apy", 0) or 0
                    tvl = pool.get("tvlUsd", 0) or 0
                    symbol = pool.get("symbol", "")
                    chain = pool.get("chain", "")

                    if apy > 10 and tvl > 1_000_000 and "USD" in symbol.upper():
                        opps.append(Opportunity(
                            source="defi",
                            title=f"DeFi Yield: {symbol} on {chain} — {apy:.1f}% APY",
                            description=f"Pool: {symbol} on {chain}. APY: {apy:.1f}%. TVL: ${tvl:,.0f}. "
                                       f"Project: {pool.get('project', 'unknown')}.",
                            estimated_value=apy,
                            url=f"https://defillama.com/yields",
                            action_type="invest",
                            metadata={"apy": apy, "tvl": tvl, "chain": chain},
                        ))
                        if len([o for o in opps if o.source == "defi"]) >= 5:
                            break
        except Exception as e:
            logger.debug(f"DeFi yields error: {e}")

        logger.info(f"Crypto: found {len(opps)} opportunities")
        return opps

    # ─── Trending Content Scanning ────────────────────────────────────

    async def scan_trending_content(self) -> list[Opportunity]:
        """Find trending topics to create monetizable content about."""
        opps = []

        # 1. HackerNews top stories (tech audience = high value)
        try:
            resp = await self.client.get("https://hacker-news.firebaseio.com/v0/topstories.json")
            if resp.status_code == 200:
                story_ids = resp.json()[:10]
                for sid in story_ids[:5]:
                    story_resp = await self.client.get(f"https://hacker-news.firebaseio.com/v0/item/{sid}.json")
                    if story_resp.status_code == 200:
                        story = story_resp.json()
                        score = story.get("score", 0)
                        if score > 100:
                            opps.append(Opportunity(
                                source="hackernews",
                                title=f"Trending: {story.get('title', '')}",
                                description=f"HN score: {score}. {story.get('descendants', 0)} comments. "
                                           f"Write a detailed article/thread about this topic with affiliate links.",
                                estimated_value=score * 0.05,  # rough content value
                                url=story.get("url", f"https://news.ycombinator.com/item?id={sid}"),
                                action_type="create_content",
                                metadata={"score": score, "comments": story.get("descendants", 0)},
                            ))
        except Exception as e:
            logger.debug(f"HN error: {e}")

        # 2. Reddit trending (multiple subreddits)
        subreddits = ["artificial", "ChatGPT", "SideProject", "Entrepreneur"]
        for sub in subreddits:
            try:
                resp = await self.client.get(
                    f"https://www.reddit.com/r/{sub}/hot.json?limit=5",
                    headers={"User-Agent": "MoneyBot/1.0"}
                )
                if resp.status_code == 200:
                    posts = resp.json().get("data", {}).get("children", [])
                    for post in posts[:2]:
                        pdata = post.get("data", {})
                        ups = pdata.get("ups", 0)
                        if ups > 50:
                            opps.append(Opportunity(
                                source="reddit",
                                title=f"r/{sub}: {pdata.get('title', '')[:80]}",
                                description=f"Upvotes: {ups}. Subreddit: r/{sub}. "
                                           f"Create content/product around this trending topic.",
                                estimated_value=ups * 0.02,
                                url=f"https://reddit.com{pdata.get('permalink', '')}",
                                action_type="create_content",
                                metadata={"subreddit": sub, "upvotes": ups},
                            ))
            except Exception as e:
                logger.debug(f"Reddit error: {e}")

        # 3. Product Hunt (new products = content opportunities)
        try:
            resp = await self.client.get("https://www.producthunt.com/")
            if resp.status_code == 200:
                opps.append(Opportunity(
                    source="producthunt",
                    title="Check Product Hunt for new tool reviews",
                    description="Write 'honest review' articles about trending PH products with affiliate links.",
                    estimated_value=5.0,
                    url="https://www.producthunt.com/",
                    action_type="create_content",
                ))
        except Exception:
            pass

        logger.info(f"Trending content: found {len(opps)} opportunities")
        return opps

    # ─── Action Execution ─────────────────────────────────────────────

    async def execute_opportunity(self, opp: Opportunity) -> dict:
        """Execute on an opportunity using Claude Code for intelligence."""
        if opp.action_type == "apply":
            return await self._auto_apply(opp)
        elif opp.action_type == "create_content":
            return await self._auto_create_content(opp)
        elif opp.action_type == "trade":
            return await self._signal_trade(opp)
        elif opp.action_type == "invest":
            return await self._signal_invest(opp)
        else:
            return {"action": "logged", "opportunity": opp.title}

    async def _auto_apply(self, opp: Opportunity) -> dict:
        """Generate a proposal for a freelance gig."""
        # Use Claude Code for short, focused proposal generation
        prompt = (
            f"Write a 100-word freelance proposal for this job. "
            f"Be specific, professional, mention relevant experience. "
            f"Job: {opp.title}. Description: {opp.description[:200]}"
        )

        proposal = self._call_claude_short(prompt)

        result = {
            "action": "proposal_generated",
            "opportunity": opp.title,
            "proposal": proposal,
            "url": opp.url,
            "estimated_value": opp.estimated_value,
        }

        # Save proposal to output
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        outfile = Path(__file__).parent.parent / "output" / f"proposal_{ts}.md"
        with open(outfile, "w") as f:
            f.write(f"# Proposal: {opp.title}\n\n")
            f.write(f"**Source:** {opp.source}\n")
            f.write(f"**URL:** {opp.url}\n")
            f.write(f"**Est. Value:** €{opp.estimated_value:.0f}\n\n")
            f.write(f"## Proposal\n\n{proposal}\n")

        logger.info(f"Proposal saved: {outfile}")
        return result

    async def _auto_create_content(self, opp: Opportunity) -> dict:
        """Create monetizable content about a trending topic."""
        prompt = (
            f"Write a 200-word SEO article intro about: {opp.title}. "
            f"Include a hook, key insight, and mention 2 related tools/products. "
            f"Add [AFFILIATE_LINK] placeholders."
        )

        content = self._call_claude_short(prompt)

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        outfile = Path(__file__).parent.parent / "output" / f"article_{ts}.md"
        with open(outfile, "w") as f:
            f.write(f"# {opp.title}\n\n")
            f.write(f"*Source: {opp.source} | {opp.url}*\n\n")
            f.write(content)

        return {
            "action": "content_created",
            "file": str(outfile),
            "topic": opp.title,
        }

    async def _signal_trade(self, opp: Opportunity) -> dict:
        """Log a trading signal (don't auto-trade — too risky)."""
        return {
            "action": "trade_signal",
            "signal": opp.title,
            "description": opp.description,
            "url": opp.url,
        }

    async def _signal_invest(self, opp: Opportunity) -> dict:
        """Log a DeFi yield opportunity."""
        return {
            "action": "yield_opportunity",
            "pool": opp.title,
            "apy": opp.metadata.get("apy", 0),
            "tvl": opp.metadata.get("tvl", 0),
            "chain": opp.metadata.get("chain", ""),
        }

    # ─── Helpers ──────────────────────────────────────────────────────

    def _call_claude_short(self, prompt: str) -> str:
        """Call Claude Code CLI with a SHORT prompt (< 30s)."""
        try:
            result = subprocess.run(
                [CLAUDE_PATH, "-p", prompt, "--output-format", "text", "--model", "haiku"],
                capture_output=True, text=True, timeout=60
            )
            if result.returncode == 0:
                return result.stdout.strip()
            return f"[Claude unavailable: {result.stderr[:100]}]"
        except subprocess.TimeoutExpired:
            return "[Claude timeout — prompt too complex]"
        except Exception as e:
            return f"[Claude error: {e}]"

    def _extract_budget(self, text: str) -> float:
        """Extract budget amount from job description."""
        patterns = [
            r'\$(\d[\d,]*)', r'€(\d[\d,]*)', r'(\d[\d,]*)\s*(?:USD|EUR|dollars|euros)',
            r'budget[:\s]*\$?€?(\d[\d,]*)',
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return float(match.group(1).replace(",", ""))
        return 50.0  # default estimate

    def _parse_salary(self, salary_str: str) -> float:
        """Parse salary string to float."""
        if not salary_str:
            return 50.0
        match = re.search(r'(\d[\d,]*)', salary_str)
        if match:
            return float(match.group(1).replace(",", ""))
        return 50.0

    def _save_opportunities(self):
        """Save opportunities to database."""
        db = get_db()
        for opp in self.opportunities:
            db.execute(
                """INSERT INTO agent_tasks (user_id, agent_type, action, input_data, output_data, status)
                   VALUES (1, 'scanner', ?, ?, ?, 'found')""",
                (opp.action_type,
                 json.dumps({"source": opp.source, "title": opp.title, "value": opp.estimated_value}),
                 json.dumps({"url": opp.url, "description": opp.description[:200]}))
            )
        db.commit()
        db.close()

    async def close(self):
        await self.client.aclose()


# ─── Standalone test ──────────────────────────────────────────────────

async def test():
    scanner = OpportunityScanner()
    opps = await scanner.scan_all()
    print(f"\n{'='*60}")
    print(f"  Found {len(opps)} opportunities")
    print(f"{'='*60}\n")
    for i, opp in enumerate(opps[:15], 1):
        print(f"  {i}. [{opp.source}] {opp.title[:60]}")
        print(f"     Value: €{opp.estimated_value:.0f} | Action: {opp.action_type}")
        print(f"     {opp.url[:80]}")
        print()
    await scanner.close()


if __name__ == "__main__":
    asyncio.run(test())
