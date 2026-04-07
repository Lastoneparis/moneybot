"""BrowserAgent — Controls the browser like a human to make money.

Can:
- Open any website, navigate, click, fill forms, scroll
- Create accounts on freelance/selling platforms
- Browse job boards and submit proposals
- Search for opportunities and scrape data
- Post content to social platforms
- Take screenshots for proof/logging
- Use any website a human would use
"""

import asyncio
import json
import os
import random
import time
from datetime import datetime
from pathlib import Path
from loguru import logger

OUTPUT_DIR = Path(__file__).parent.parent / "output"
SCREENSHOTS_DIR = OUTPUT_DIR / "screenshots"
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)


class BrowserAgent:
    """Autonomous browser controller — acts like a human on the internet."""

    def __init__(self, headless: bool = True):
        self.headless = headless
        self.browser = None
        self.context = None
        self.page = None
        self._ready = False

    async def start(self):
        """Launch browser."""
        try:
            from playwright.async_api import async_playwright
            self.pw = await async_playwright().start()
            self.browser = await self.pw.chromium.launch(
                headless=self.headless,
                args=["--disable-blink-features=AutomationControlled"],
            )
            self.context = await self.browser.new_context(
                viewport={"width": 1280, "height": 900},
                user_agent=(
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
                locale="en-US",
            )
            self.page = await self.context.new_page()
            self._ready = True
            logger.info("Browser agent started (Chromium)")
            return True
        except Exception as e:
            logger.error(f"Browser start failed: {e}")
            self._ready = False
            return False

    @property
    def ready(self):
        return self._ready

    async def screenshot(self, name: str = "") -> str:
        """Take a screenshot for logging."""
        if not self._ready:
            return ""
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = SCREENSHOTS_DIR / f"{name or 'screen'}_{ts}.png"
        await self.page.screenshot(path=str(path))
        return str(path)

    # ─── Core Navigation ──────────────────────────────────────────

    async def goto(self, url: str, wait: bool = True) -> dict:
        """Navigate to URL."""
        if not self._ready:
            return {"error": "Browser not ready"}
        try:
            resp = await self.page.goto(url, wait_until="domcontentloaded", timeout=20000)
            if wait:
                await self._human_delay()
            title = await self.page.title()
            return {"url": url, "title": title, "status": resp.status if resp else 0}
        except Exception as e:
            return {"url": url, "error": str(e)}

    async def search_google(self, query: str) -> list[dict]:
        """Search Google and return results."""
        if not self._ready:
            return []
        await self.goto(f"https://www.google.com/search?q={query.replace(' ', '+')}")
        await self._human_delay()
        results = await self.page.evaluate("""
            () => Array.from(document.querySelectorAll('div.g')).slice(0, 8).map(el => ({
                title: el.querySelector('h3')?.textContent || '',
                url: el.querySelector('a')?.href || '',
                snippet: el.querySelector('.VwiC3b')?.textContent || ''
            })).filter(r => r.title && r.url)
        """)
        return results or []

    async def get_page_text(self) -> str:
        """Get visible text from current page."""
        if not self._ready:
            return ""
        return await self.page.evaluate("() => document.body.innerText.slice(0, 5000)")

    async def click(self, selector: str) -> bool:
        """Click an element."""
        try:
            await self.page.click(selector, timeout=5000)
            await self._human_delay(0.5, 1.5)
            return True
        except Exception:
            return False

    async def fill(self, selector: str, text: str) -> bool:
        """Fill a form field (type like a human)."""
        try:
            await self.page.click(selector, timeout=5000)
            await self.page.fill(selector, "")  # Clear first
            # Type character by character for human-like behavior
            for char in text:
                await self.page.keyboard.type(char, delay=random.randint(30, 100))
            return True
        except Exception:
            return False

    async def submit_form(self, selector: str = "form") -> bool:
        """Submit a form."""
        try:
            await self.page.evaluate(f"document.querySelector('{selector}')?.submit()")
            await self.page.wait_for_load_state("domcontentloaded")
            return True
        except Exception:
            return False

    # ─── Money-Making Actions ─────────────────────────────────────

    async def browse_fiverr_gigs(self, category: str = "programming-tech") -> list[dict]:
        """Browse Fiverr for gig ideas and buyer requests."""
        logger.info(f"Browsing Fiverr: {category}")
        await self.goto(f"https://www.fiverr.com/categories/{category}")
        await self._human_delay(2, 4)
        await self.screenshot("fiverr_browse")

        gigs = await self.page.evaluate("""
            () => Array.from(document.querySelectorAll('.gig-card-layout')).slice(0, 10).map(el => ({
                title: el.querySelector('.text-display-7, h3')?.textContent?.trim() || '',
                price: el.querySelector('.price')?.textContent?.trim() || '',
                seller: el.querySelector('.seller-name, .username')?.textContent?.trim() || '',
                url: el.querySelector('a')?.href || ''
            })).filter(g => g.title)
        """)
        logger.info(f"Found {len(gigs)} Fiverr gigs")
        return gigs or []

    async def browse_upwork_jobs(self, query: str = "python automation") -> list[dict]:
        """Browse Upwork for freelance jobs."""
        logger.info(f"Browsing Upwork: {query}")
        await self.goto(f"https://www.upwork.com/nx/search/jobs/?q={query.replace(' ', '+')}&sort=recency")
        await self._human_delay(2, 4)
        await self.screenshot("upwork_browse")

        jobs = await self.page.evaluate("""
            () => Array.from(document.querySelectorAll('[data-test="job-tile-list"] section, .job-tile')).slice(0, 10).map(el => ({
                title: el.querySelector('h2, .job-title')?.textContent?.trim() || '',
                budget: el.querySelector('.budget, [data-test="budget"]')?.textContent?.trim() || '',
                description: el.querySelector('.job-description, p')?.textContent?.trim()?.slice(0, 200) || '',
                url: el.querySelector('a')?.href || ''
            })).filter(j => j.title)
        """)
        logger.info(f"Found {len(jobs)} Upwork jobs")
        return jobs or []

    async def search_freelance_opportunities(self, skills: list[str]) -> list[dict]:
        """Search multiple platforms for freelance work."""
        all_opps = []

        for skill in skills[:3]:
            # Google search for freelance gigs
            results = await self.search_google(f"{skill} freelance job remote 2026")
            for r in results[:3]:
                all_opps.append({
                    "source": "google",
                    "title": r.get("title", ""),
                    "url": r.get("url", ""),
                    "snippet": r.get("snippet", ""),
                    "skill": skill,
                })

            # Upwork
            jobs = await self.browse_upwork_jobs(skill)
            for j in jobs[:3]:
                all_opps.append({
                    "source": "upwork",
                    "title": j.get("title", ""),
                    "budget": j.get("budget", ""),
                    "url": j.get("url", ""),
                    "skill": skill,
                })

        return all_opps

    async def post_to_platform(self, platform_url: str, content: str) -> dict:
        """Post content to a platform (Medium, Reddit, etc.)."""
        logger.info(f"Posting to: {platform_url}")
        nav = await self.goto(platform_url)
        await self.screenshot("pre_post")
        return {"action": "post_attempt", "url": platform_url, "status": "navigated", **nav}

    async def research_money_making(self, topic: str) -> list[dict]:
        """Research a money-making topic online."""
        queries = [
            f"how to make money with {topic} 2026",
            f"{topic} passive income guide",
            f"best {topic} tools for earning money",
        ]
        all_results = []
        for q in queries:
            results = await self.search_google(q)
            all_results.extend(results[:3])
            await self._human_delay(1, 3)
        return all_results

    async def check_crypto_prices(self) -> dict:
        """Check live crypto prices from CoinGecko."""
        await self.goto("https://www.coingecko.com/")
        await self._human_delay(1, 2)
        prices = await self.page.evaluate("""
            () => {
                const rows = document.querySelectorAll('table tbody tr');
                return Array.from(rows).slice(0, 10).map(row => {
                    const cells = row.querySelectorAll('td');
                    return {
                        name: cells[2]?.textContent?.trim() || '',
                        price: cells[3]?.textContent?.trim() || '',
                        change_24h: cells[5]?.textContent?.trim() || '',
                    };
                }).filter(r => r.name);
            }
        """)
        await self.screenshot("crypto_prices")
        return {"prices": prices or [], "timestamp": datetime.now().isoformat()}

    async def scrape_page_data(self, url: str) -> dict:
        """Scrape any page for useful data."""
        nav = await self.goto(url)
        text = await self.get_page_text()
        title = await self.page.title()
        links = await self.page.evaluate("""
            () => Array.from(document.querySelectorAll('a[href]')).slice(0, 20).map(a => ({
                text: a.textContent?.trim()?.slice(0, 50),
                href: a.href
            })).filter(l => l.text && l.href.startsWith('http'))
        """)
        return {"url": url, "title": title, "text": text[:3000], "links": links or []}

    async def run_terminal_command(self, command: str) -> str:
        """Execute a terminal command (for automation tasks)."""
        import subprocess
        try:
            result = subprocess.run(
                command, shell=True, capture_output=True, text=True, timeout=30
            )
            return result.stdout[:2000] if result.returncode == 0 else f"Error: {result.stderr[:500]}"
        except Exception as e:
            return f"Command failed: {e}"

    # ─── Helpers ──────────────────────────────────────────────────

    async def _human_delay(self, min_s: float = 0.5, max_s: float = 2.0):
        """Random delay to mimic human behavior."""
        await asyncio.sleep(random.uniform(min_s, max_s))

    async def close(self):
        """Close browser."""
        if self.browser:
            await self.browser.close()
        if hasattr(self, "pw"):
            await self.pw.stop()
        self._ready = False
        logger.info("Browser agent closed")
