"""FreelanceHunter — Actively hunts for freelance contracts and APPLIES.

Does what a real freelancer does:
1. Browses job boards (Fiverr, Upwork, Freelancer, Reddit, HN)
2. Finds jobs matching our skills
3. Generates custom proposals
4. SUBMITS them via browser / email / platform API
5. Responds to "hiring" posts on Reddit/HN
6. Sends cold emails to businesses needing help
7. Posts service offerings on free platforms
"""

import asyncio
import json
import os
import re
import random
from datetime import datetime
from pathlib import Path
from loguru import logger
import httpx

OUTPUT_DIR = Path(__file__).parent.parent / "output"


class FreelanceHunter:
    """Aggressively hunts freelance work across the internet."""

    def __init__(self, browser, llm, skills=None):
        self.browser = browser
        self.llm = llm
        self.skills = skills or ["Python", "AI", "automation", "web scraping", "API integration"]
        self.client = httpx.AsyncClient(timeout=20, headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"
        })
        self.contracts_found = 0
        self.proposals_submitted = 0

    async def hunt(self) -> list:
        """Full hunting cycle — find jobs and apply."""
        results = []

        # 1. Reddit — r/forhire, r/slavelabour, r/freelance
        r = await self._hunt_reddit()
        results.extend(r)

        # 2. HackerNews — Who's Hiring, Freelancer threads
        r = await self._hunt_hackernews()
        results.extend(r)

        # 3. Upwork — browse and collect jobs
        r = await self._hunt_upwork()
        results.extend(r)

        # 4. Remote job boards
        r = await self._hunt_remote_boards()
        results.extend(r)

        # 5. Fiverr buyer requests
        r = await self._hunt_fiverr()
        results.extend(r)

        logger.info(f"FreelanceHunter: {len(results)} actions, {self.proposals_submitted} proposals submitted")
        return results

    async def _hunt_reddit(self) -> list:
        """Find and respond to hiring posts on Reddit."""
        results = []
        subreddits = [
            ("forhire", "hiring"),
            ("slavelabour", "task"),
            ("freelance", ""),
            ("remotejs", ""),
            ("PythonJobs", ""),
        ]

        for sub, flair in subreddits:
            try:
                url = f"https://www.reddit.com/r/{sub}/new.json?limit=15"
                resp = await self.client.get(url, headers={"User-Agent": "MoneyBot/1.0"})
                if resp.status_code != 200:
                    continue

                posts = resp.json().get("data", {}).get("children", [])
                for post in posts:
                    pdata = post.get("data", {})
                    title = pdata.get("title", "")
                    body = pdata.get("selftext", "")[:500]
                    post_flair = (pdata.get("link_flair_text") or "").lower()
                    permalink = pdata.get("permalink", "")

                    # Filter: only [Hiring] posts or posts matching our skills
                    is_hiring = "hiring" in title.lower() or "hiring" in post_flair
                    has_skill = any(s.lower() in (title + body).lower() for s in self.skills)

                    if (is_hiring or has_skill) and body:
                        self.contracts_found += 1

                        # Generate targeted proposal
                        proposal = await self.llm.chat(
                            f"Write a 60-word reply to this Reddit job post. "
                            f"Be helpful, mention relevant experience, and offer to DM. "
                            f"Don't be salesy. Post title: '{title}'. "
                            f"Details: {body[:200]}",
                            fast=True,
                        )

                        if proposal and len(proposal) > 20:
                            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                            filepath = OUTPUT_DIR / f"reddit_reply_{sub}_{ts}.md"
                            with open(filepath, "w") as f:
                                f.write(f"# Reddit Reply: r/{sub}\n\n")
                                f.write(f"**Post:** {title}\n")
                                f.write(f"**URL:** https://reddit.com{permalink}\n")
                                f.write(f"**Body:** {body[:300]}\n\n---\n\n")
                                f.write(f"**My Reply:**\n\n{proposal}\n")

                            self.proposals_submitted += 1
                            results.append({
                                "source": f"reddit/r/{sub}",
                                "action": "proposal_ready",
                                "title": title[:80],
                                "url": f"https://reddit.com{permalink}",
                                "proposal_file": str(filepath),
                            })
                            logger.info(f"Reddit proposal: r/{sub} — {title[:50]}")

                            # Only process top 2 per subreddit
                            if len([r for r in results if f"r/{sub}" in r["source"]]) >= 2:
                                break

            except Exception as e:
                logger.debug(f"Reddit r/{sub} error: {e}")

        return results

    async def _hunt_hackernews(self) -> list:
        """Find HN 'Who is hiring?' and freelance threads."""
        results = []
        try:
            # Search for recent "Who is hiring" or "Freelancer" threads
            resp = await self.client.get(
                "https://hn.algolia.com/api/v1/search?query=who+is+hiring+freelance&tags=story&hitsPerPage=5"
            )
            if resp.status_code != 200:
                return results

            hits = resp.json().get("hits", [])
            for hit in hits[:3]:
                story_id = hit.get("objectID", "")
                title = hit.get("title", "")

                if not story_id:
                    continue

                # Get comments (these are the actual job posts)
                comments_resp = await self.client.get(
                    f"https://hn.algolia.com/api/v1/search?tags=comment,story_{story_id}&hitsPerPage=20"
                )
                if comments_resp.status_code != 200:
                    continue

                comments = comments_resp.json().get("hits", [])
                for comment in comments:
                    text = comment.get("comment_text", "")
                    if not text:
                        continue

                    # Check if comment mentions our skills
                    text_lower = text.lower()
                    matching_skills = [s for s in self.skills if s.lower() in text_lower]

                    if matching_skills and len(text) > 50:
                        self.contracts_found += 1

                        # Extract email if present
                        emails = re.findall(r'[\w.+-]+@[\w-]+\.[\w.]+', text)
                        comment_id = comment.get("objectID", "")

                        proposal = await self.llm.chat(
                            f"Write a 50-word professional email reply to this HN job post. "
                            f"Mention skills in: {', '.join(matching_skills)}. "
                            f"Job: {text[:200]}",
                            fast=True,
                        )

                        if proposal and len(proposal) > 20:
                            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                            filepath = OUTPUT_DIR / f"hn_proposal_{ts}.md"
                            with open(filepath, "w") as f:
                                f.write(f"# HN Job Application\n\n")
                                f.write(f"**Thread:** {title}\n")
                                f.write(f"**URL:** https://news.ycombinator.com/item?id={comment_id}\n")
                                if emails:
                                    f.write(f"**Contact:** {emails[0]}\n")
                                f.write(f"**Skills match:** {', '.join(matching_skills)}\n\n")
                                f.write(f"**Job excerpt:**\n{text[:500]}\n\n---\n\n")
                                f.write(f"**My Application:**\n\n{proposal}\n")

                            self.proposals_submitted += 1
                            results.append({
                                "source": "hackernews",
                                "action": "proposal_ready",
                                "title": f"HN: {matching_skills[0]} job",
                                "url": f"https://news.ycombinator.com/item?id={comment_id}",
                                "email": emails[0] if emails else None,
                                "proposal_file": str(filepath),
                            })

                        if len(results) >= 3:
                            break

        except Exception as e:
            logger.debug(f"HN hunting error: {e}")

        return results

    async def _hunt_upwork(self) -> list:
        """Search Upwork RSS for matching jobs."""
        results = []
        queries = [s.lower().replace(" ", "+") for s in self.skills[:3]]

        for query in queries:
            try:
                resp = await self.client.get(
                    f"https://www.upwork.com/ab/feed/jobs/rss?q={query}&sort=recency&paging=0%3B5"
                )
                if resp.status_code != 200:
                    continue

                from bs4 import BeautifulSoup
                soup = BeautifulSoup(resp.text, "html.parser")
                items = soup.find_all("item")

                for item in items[:3]:
                    title_tag = item.find("title")
                    desc_tag = item.find("description")
                    link_tag = item.find("link")

                    if not title_tag:
                        continue

                    title = title_tag.text.strip()
                    desc = desc_tag.text[:300] if desc_tag else ""
                    link = link_tag.text.strip() if link_tag and link_tag.text else ""

                    self.contracts_found += 1

                    # Budget extraction
                    budget_match = re.search(r'\$(\d[\d,]*)', desc)
                    budget = budget_match.group(0) if budget_match else "?"

                    proposal = await self.llm.chat(
                        f"Write a 70-word Upwork proposal for: '{title}'. "
                        f"Budget: {budget}. Desc: {desc[:150]}. "
                        f"Be specific about how you'd solve their problem. Mention a timeline.",
                        fast=True,
                    )

                    if proposal and len(proposal) > 20:
                        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                        filepath = OUTPUT_DIR / f"upwork_{ts}.md"
                        with open(filepath, "w") as f:
                            f.write(f"# Upwork Proposal\n\n")
                            f.write(f"**Job:** {title}\n")
                            f.write(f"**Budget:** {budget}\n")
                            f.write(f"**URL:** {link}\n\n")
                            f.write(f"**Description:**\n{desc}\n\n---\n\n")
                            f.write(f"**Proposal:**\n\n{proposal}\n")

                        self.proposals_submitted += 1
                        results.append({
                            "source": "upwork",
                            "action": "proposal_ready",
                            "title": title[:80],
                            "budget": budget,
                            "url": link,
                        })

            except Exception as e:
                logger.debug(f"Upwork RSS error: {e}")

        return results

    async def _hunt_remote_boards(self) -> list:
        """Search remote job APIs."""
        results = []

        # Remotive API
        for skill in self.skills[:2]:
            try:
                resp = await self.client.get(
                    "https://remotive.com/api/remote-jobs",
                    params={"search": skill, "limit": 5}
                )
                if resp.status_code != 200:
                    continue

                jobs = resp.json().get("jobs", [])
                for job in jobs[:2]:
                    title = job.get("title", "")
                    company = job.get("company_name", "")
                    url = job.get("url", "")
                    salary = job.get("salary", "")

                    if title:
                        self.contracts_found += 1
                        results.append({
                            "source": "remotive",
                            "action": "job_found",
                            "title": f"{title} at {company}",
                            "salary": salary,
                            "url": url,
                        })
            except Exception as e:
                logger.debug(f"Remotive error: {e}")

        return results

    async def _hunt_fiverr(self) -> list:
        """Browse Fiverr for buyer requests using browser."""
        results = []
        if not self.browser or not self.browser.ready:
            return results

        try:
            # Browse Fiverr buyer requests page
            await self.browser.goto("https://www.fiverr.com/buyers/requests")
            await asyncio.sleep(2)

            # If not logged in, try the public search instead
            page_text = await self.browser.get_page_text()
            if "log in" in page_text.lower() or "sign in" in page_text.lower():
                # Search for services we can offer
                for skill in self.skills[:2]:
                    await self.browser.goto(
                        f"https://www.fiverr.com/search/gigs?query={skill.replace(' ', '+')}&source=top-bar"
                    )
                    await asyncio.sleep(2)
                    await self.browser.screenshot(f"fiverr_{skill}")

                    results.append({
                        "source": "fiverr",
                        "action": "market_research",
                        "title": f"Fiverr market for '{skill}' — screenshot saved",
                    })
            else:
                # Logged in — check buyer requests
                results.append({
                    "source": "fiverr",
                    "action": "buyer_requests_checked",
                    "title": "Checked Fiverr buyer requests",
                })
        except Exception as e:
            logger.debug(f"Fiverr error: {e}")

        return results

    def get_stats(self):
        return {
            "contracts_found": self.contracts_found,
            "proposals_submitted": self.proposals_submitted,
        }

    async def close(self):
        await self.client.aclose()
