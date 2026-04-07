"""DistributorAgent — Actually puts content WHERE PEOPLE SEE IT and can PAY.

This is the missing piece. The bot creates great content but it stays on disk.
This agent publishes to real platforms with real traffic.

Free distribution channels (no account needed):
1. GitHub Gists (public, indexed by Google)
2. Pastebin-like sites
3. Dev.to (API, free)
4. Hashnode (API, free)
5. Reddit (comment with value + link)

Channels needing accounts (browser agent creates them):
6. Medium (Partner Program = $$ per read)
7. Gumroad (sell products directly)
8. Twitter/X (drive traffic)
"""

import os
import json
import asyncio
import httpx
from datetime import datetime
from pathlib import Path
from loguru import logger

OUTPUT_DIR = Path(__file__).parent.parent / "output"


class DistributorAgent:
    """Publishes content to real platforms where it can earn money."""

    def __init__(self):
        self.client = httpx.AsyncClient(timeout=30)
        self.published = []

    async def distribute_article(self, title: str, content: str, stripe_links: list = None) -> list[dict]:
        """Publish an article to multiple free platforms."""
        results = []

        # Add Stripe links as CTA at the bottom
        if stripe_links:
            content += "\n\n---\n\n**Recommended Resources:**\n"
            for link in stripe_links:
                content += f"- [{link['name']}]({link['url']}) — {link['price']}\n"

        # 1. GitHub Gist (public, SEO indexed)
        r = await self._publish_gist(title, content)
        if r:
            results.append(r)

        # 2. Dev.to (if API key available)
        devto_key = os.getenv("DEVTO_API_KEY", "")
        if devto_key:
            r = await self._publish_devto(title, content, devto_key)
            if r:
                results.append(r)

        # 3. Hashnode (if API key available)
        hashnode_key = os.getenv("HASHNODE_API_KEY", "")
        if hashnode_key:
            r = await self._publish_hashnode(title, content, hashnode_key)
            if r:
                results.append(r)

        # 4. Telegraph (Telegram's instant view — no account needed!)
        r = await self._publish_telegraph(title, content)
        if r:
            results.append(r)

        self.published.extend(results)
        return results

    async def _publish_gist(self, title: str, content: str) -> dict:
        """Publish as a public GitHub Gist (no auth needed for reading, needs token for creating)."""
        gh_token = os.getenv("GITHUB_TOKEN", "")
        if not gh_token:
            # Try to get from git config
            import subprocess
            try:
                result = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=5)
                if result.returncode == 0:
                    gh_token = result.stdout.strip()
            except Exception:
                pass

        if not gh_token:
            return None

        try:
            filename = title.lower().replace(" ", "-")[:50] + ".md"
            resp = await self.client.post(
                "https://api.github.com/gists",
                headers={
                    "Authorization": f"Bearer {gh_token}",
                    "Accept": "application/vnd.github.v3+json",
                },
                json={
                    "description": title,
                    "public": True,
                    "files": {filename: {"content": f"# {title}\n\n{content}"}},
                },
            )
            if resp.status_code == 201:
                data = resp.json()
                url = data.get("html_url", "")
                logger.info(f"Published Gist: {url}")
                return {"platform": "github_gist", "url": url, "title": title}
        except Exception as e:
            logger.debug(f"Gist error: {e}")
        return None

    async def _publish_telegraph(self, title: str, content: str) -> dict:
        """Publish to Telegraph (Telegram's instant view) — NO ACCOUNT NEEDED."""
        try:
            # Create Telegraph account (anonymous, instant)
            acc_resp = await self.client.post(
                "https://api.telegra.ph/createAccount",
                json={
                    "short_name": "MoneyBot",
                    "author_name": "MoneyBot AI",
                    "author_url": "https://github.com",
                },
            )
            if acc_resp.status_code != 200:
                return None

            token = acc_resp.json().get("result", {}).get("access_token", "")
            if not token:
                return None

            # Convert markdown to Telegraph content nodes
            paragraphs = content.split("\n\n")
            nodes = []
            for p in paragraphs:
                p = p.strip()
                if not p:
                    continue
                if p.startswith("# "):
                    nodes.append({"tag": "h3", "children": [p[2:]]})
                elif p.startswith("## "):
                    nodes.append({"tag": "h4", "children": [p[3:]]})
                elif p.startswith("- "):
                    items = p.split("\n")
                    li_nodes = []
                    for item in items:
                        li_nodes.append({"tag": "li", "children": [item.lstrip("- ")]})
                    nodes.append({"tag": "ul", "children": li_nodes})
                else:
                    nodes.append({"tag": "p", "children": [p]})

            if not nodes:
                nodes = [{"tag": "p", "children": [content[:4000]]}]

            # Create page
            page_resp = await self.client.post(
                "https://api.telegra.ph/createPage",
                json={
                    "access_token": token,
                    "title": title[:256],
                    "author_name": "MoneyBot AI",
                    "content": nodes[:50],  # Telegraph limit
                    "return_content": False,
                },
            )
            if page_resp.status_code == 200:
                result = page_resp.json().get("result", {})
                url = result.get("url", "")
                if url:
                    logger.info(f"Published Telegraph: {url}")
                    return {"platform": "telegraph", "url": url, "title": title}
        except Exception as e:
            logger.debug(f"Telegraph error: {e}")
        return None

    async def _publish_devto(self, title: str, content: str, api_key: str) -> dict:
        """Publish to Dev.to."""
        try:
            resp = await self.client.post(
                "https://dev.to/api/articles",
                headers={"api-key": api_key, "Content-Type": "application/json"},
                json={
                    "article": {
                        "title": title,
                        "body_markdown": content,
                        "published": True,
                        "tags": ["ai", "productivity", "money"],
                    }
                },
            )
            if resp.status_code == 201:
                data = resp.json()
                url = data.get("url", "")
                logger.info(f"Published Dev.to: {url}")
                return {"platform": "devto", "url": url, "title": title}
        except Exception as e:
            logger.debug(f"Dev.to error: {e}")
        return None

    async def _publish_hashnode(self, title: str, content: str, api_key: str) -> dict:
        """Publish to Hashnode."""
        # Hashnode uses GraphQL
        return None  # TODO: implement when user provides key

    def get_published_urls(self) -> list[dict]:
        """Return all published content URLs."""
        return self.published

    async def close(self):
        await self.client.aclose()
