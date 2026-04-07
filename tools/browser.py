"""Browser automation tool using Playwright."""

from loguru import logger


class BrowserTool:
    """Web browser automation for scraping, form filling, and research."""

    def __init__(self):
        self.browser = None
        self.context = None

    async def init(self):
        """Initialize Playwright browser."""
        try:
            from playwright.async_api import async_playwright
            self.pw = await async_playwright().start()
            self.browser = await self.pw.chromium.launch(headless=True)
            self.context = await self.browser.new_context(
                user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) MoneyBot/1.0"
            )
            logger.info("Browser tool initialized")
        except Exception as e:
            logger.warning(f"Browser init failed (install playwright first): {e}")

    async def search(self, query: str) -> list[dict]:
        """Search the web and return results."""
        if not self.context:
            return [{"note": "Browser not initialized", "query": query}]

        page = await self.context.new_page()
        try:
            await page.goto(f"https://duckduckgo.com/?q={query}", wait_until="networkidle")
            results = await page.evaluate("""
                () => Array.from(document.querySelectorAll('.result')).slice(0, 5).map(r => ({
                    title: r.querySelector('.result__title')?.textContent?.trim() || '',
                    url: r.querySelector('.result__url')?.textContent?.trim() || '',
                    snippet: r.querySelector('.result__snippet')?.textContent?.trim() || ''
                }))
            """)
            return results
        except Exception as e:
            logger.error(f"Search error: {e}")
            return [{"error": str(e)}]
        finally:
            await page.close()

    async def scrape(self, url: str) -> dict:
        """Scrape a web page and return its content."""
        if not self.context:
            return {"note": "Browser not initialized", "url": url}

        page = await self.context.new_page()
        try:
            await page.goto(url, wait_until="networkidle", timeout=15000)
            title = await page.title()
            text = await page.evaluate("() => document.body.innerText.slice(0, 5000)")
            return {"url": url, "title": title, "text": text}
        except Exception as e:
            logger.error(f"Scrape error: {e}")
            return {"url": url, "error": str(e)}
        finally:
            await page.close()

    async def close(self):
        if self.browser:
            await self.browser.close()
        if hasattr(self, 'pw'):
            await self.pw.stop()
