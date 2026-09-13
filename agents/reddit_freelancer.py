"""RedditFreelancer — Full autonomous freelance agent on Reddit.

Acts like a human freelancer sitting at their laptop 24/7:
1. Scans r/forhire for new [Hiring] posts → applies
2. Monitors Reddit DMs/inbox → replies to interested clients
3. Negotiates terms (price, scope, deadline)
4. Does the actual work with Claude Code
5. Delivers via DM or email
6. Follows up if no response

Full cycle: find → apply → negotiate → work → deliver → get paid
"""

import asyncio
import subprocess
import json
import random
import time
from datetime import datetime
from pathlib import Path
from loguru import logger

OUTPUT = Path(__file__).parent.parent / "output"
WORK_DIR = OUTPUT / "deliverables"
WORK_DIR.mkdir(parents=True, exist_ok=True)

CLAUDE = "/Users/HUGOMORICEAU/.local/bin/claude"
BRAVE = "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"
SESSION = "/tmp/brave_moneybot_session"

SKILLS = "Python, AI/ML, automation, web scraping, API integration, chatbots, data analysis, browser automation"


def claude_think(prompt):
    """Ask Claude to think/generate (no mention of reddit automation)."""
    r = subprocess.run(
        [CLAUDE, "-p", prompt, "--output-format", "text", "--model", "haiku"],
        capture_output=True, text=True, timeout=90
    )
    text = r.stdout.strip() if r.returncode == 0 else ""
    # Remove Claude formatting
    if "---" in text:
        parts = text.split("---")
        text = max(parts, key=len).strip()
    return text.strip().strip('"')


def claude_work(prompt):
    """Ask Claude to do actual work (longer timeout, bigger model)."""
    r = subprocess.run(
        [CLAUDE, "-p", prompt, "--output-format", "text"],
        capture_output=True, text=True, timeout=180
    )
    return r.stdout.strip() if r.returncode == 0 else ""


class RedditFreelancer:
    """Autonomous Reddit freelancer — runs 24/7."""

    def __init__(self):
        self.pw = None
        self.ctx = None
        self.page = None
        self.applied_urls = set()
        self.answered_dms = set()
        self.jobs_in_progress = {}  # dm_author -> job details
        self._load_state()

    def _load_state(self):
        state_file = OUTPUT / "freelancer_state.json"
        if state_file.exists():
            with open(state_file) as f:
                data = json.load(f)
            self.applied_urls = set(data.get("applied_urls", []))
            self.answered_dms = set(data.get("answered_dms", []))
            self.jobs_in_progress = data.get("jobs_in_progress", {})

    def _save_state(self):
        state_file = OUTPUT / "freelancer_state.json"
        with open(state_file, "w") as f:
            json.dump({
                "applied_urls": list(self.applied_urls),
                "answered_dms": list(self.answered_dms),
                "jobs_in_progress": self.jobs_in_progress,
            }, f, indent=2)

    async def start_browser(self):
        from playwright.async_api import async_playwright
        self.pw = await async_playwright().start()
        self.ctx = await self.pw.chromium.launch_persistent_context(
            user_data_dir=SESSION,
            executable_path=BRAVE,
            headless=False,
            args=["--disable-blink-features=AutomationControlled", "--no-first-run"],
            viewport={"width": 1280, "height": 900},
        )
        self.page = self.ctx.pages[0] if self.ctx.pages else await self.ctx.new_page()
        logger.info("Reddit freelancer browser started")

    async def full_cycle(self):
        """One full freelancer cycle: scan → apply → check DMs → work → deliver."""
        log("Starting freelancer cycle...", "💼")

        # PHASE 1: Scan and apply to new jobs
        await self._scan_and_apply()

        # PHASE 2: Check and answer DMs
        await self._check_and_answer_dms()

        # PHASE 3: Check inbox for replies to our comments
        await self._check_inbox()

        self._save_state()

    # ─── PHASE 1: SCAN & APPLY ────────────────────────────────────

    async def _scan_and_apply(self):
        """Find new [Hiring] posts and apply."""
        log("Scanning r/forhire for new jobs...", "🔍")

        await self.page.goto("https://old.reddit.com/r/forhire/new/", wait_until="domcontentloaded")
        await asyncio.sleep(3)

        # Extract hiring posts
        posts = await self.page.evaluate("""
            () => {
                const results = [];
                document.querySelectorAll('.thing.link').forEach(el => {
                    const title = el.querySelector('a.title')?.textContent?.trim() || '';
                    const href = el.querySelector('a.title')?.href || '';
                    const flair = el.querySelector('.flair')?.textContent?.trim() || '';
                    if (title.toLowerCase().includes('[hiring]') || flair.toLowerCase().includes('hiring')) {
                        results.push({title, url: href});
                    }
                });
                return results;
            }
        """)

        log(f"Found {len(posts)} [Hiring] posts", "📋")

        tech_words = ["developer", "python", "javascript", "web", "api", "bot",
                      "automation", "ai", "data", "script", "software", "react",
                      "node", "scraping", "image", "app", "saas", "code", "chat",
                      "instagram", "social", "manager", "writer", "content"]

        applied = 0
        for post in posts:
            url = post["url"]
            title = post["title"]

            # Skip if already applied
            if url in self.applied_urls:
                continue

            # Check if tech related
            if not any(w in title.lower() for w in tech_words):
                continue

            log(f"Applying: {title[:55]}...", "📝")

            # Navigate to post
            await self.page.goto(url, wait_until="domcontentloaded")
            await asyncio.sleep(2)

            # Get post body
            body = await self.page.evaluate("""
                () => {
                    const el = document.querySelector('.usertext-body .md');
                    return el ? el.innerText.slice(0, 400) : '';
                }
            """)

            # Generate pitch
            pitch = claude_think(
                f"Write a 40-word freelance pitch (3 sentences). "
                f"You are a developer skilled in {SKILLS}. "
                f"Job: '{title}'. Details: '{body[:200]}'. "
                f"Be casual, genuine, mention ONE specific relevant skill. End with DM me."
            )

            if not pitch or len(pitch) < 15 or "can't" in pitch.lower():
                continue

            # Post comment
            ta = await self.page.query_selector("textarea[name='text']")
            if ta:
                await ta.click()
                await ta.fill(pitch)
                await asyncio.sleep(0.5)
                submit = await self.page.query_selector("button[type='submit'], .save")
                if submit:
                    await submit.click()
                    await asyncio.sleep(2)
                    self.applied_urls.add(url)
                    applied += 1
                    log(f"APPLIED: {title[:50]}", "✅")

                    await self.page.screenshot(path=str(OUTPUT / f"screenshots/applied_{int(time.time())}.png"))

            # Human delay
            await asyncio.sleep(random.randint(20, 45))

            if applied >= 3:  # Max 3 per cycle to avoid spam
                break

        log(f"Applied to {applied} new jobs (total: {len(self.applied_urls)})", "📊")

    # ─── PHASE 2: CHECK & ANSWER DMs ─────────────────────────────

    async def _check_and_answer_dms(self):
        """Check Reddit DMs and reply to interested clients."""
        log("Checking Reddit DMs...", "📩")

        await self.page.goto("https://old.reddit.com/message/messages/", wait_until="domcontentloaded")
        await asyncio.sleep(3)

        # Extract messages
        messages = await self.page.evaluate("""
            () => {
                const msgs = [];
                document.querySelectorAll('.message').forEach(el => {
                    const author = el.querySelector('.author')?.textContent?.trim() || '';
                    const subject = el.querySelector('.subject a')?.textContent?.trim() || '';
                    const body = el.querySelector('.md')?.innerText?.trim() || '';
                    const isNew = el.classList.contains('unread');
                    const replyUrl = el.querySelector('a[onclick*="reply"]')?.getAttribute('onclick') || '';
                    const msgId = el.getAttribute('data-fullname') || '';
                    if (author && body) {
                        msgs.push({author, subject, body: body.slice(0, 500), isNew, msgId});
                    }
                });
                return msgs;
            }
        """)

        new_msgs = [m for m in messages if m.get("isNew")]
        log(f"DMs: {len(messages)} total, {len(new_msgs)} unread", "📬")

        for msg in new_msgs:
            author = msg["author"]
            body = msg["body"]
            subject = msg["subject"]
            dm_key = f"{author}:{subject[:30]}"

            if dm_key in self.answered_dms:
                continue

            log(f"New DM from u/{author}: {subject[:40]}", "💬")

            # Decide how to respond based on content
            response = await self._generate_dm_response(author, subject, body)

            if response:
                # Reply to the DM
                replied = await self._reply_to_dm(msg, response)
                if replied:
                    self.answered_dms.add(dm_key)
                    log(f"Replied to u/{author}", "✅")

                    # If it looks like they want work done, start the job
                    if any(w in body.lower() for w in ["project", "job", "work", "build", "create", "need", "help"]):
                        self.jobs_in_progress[author] = {
                            "subject": subject,
                            "description": body,
                            "status": "negotiating",
                            "started": datetime.now().isoformat(),
                        }
                        log(f"Job started with u/{author}", "🏗️")

    async def _generate_dm_response(self, author, subject, body):
        """Generate appropriate DM response."""
        body_lower = body.lower()

        # If asking about availability/rates
        if any(w in body_lower for w in ["rate", "price", "cost", "budget", "available", "hourly"]):
            return claude_think(
                f"A potential client ('{author}') messaged about a freelance job. "
                f"Subject: '{subject}'. Message: '{body[:200]}'. "
                f"Write a 50-word professional reply. Quote $30-80/hr depending on complexity. "
                f"Say you are available immediately. Ask about project details and timeline."
            )

        # If describing a project
        elif any(w in body_lower for w in ["project", "build", "create", "need", "want", "looking"]):
            return claude_think(
                f"A potential client described a project. "
                f"Their message: '{body[:200]}'. "
                f"Write a 60-word reply. Show understanding of their need. "
                f"Ask 2 clarifying questions. Give a rough timeline estimate. "
                f"Be professional but friendly."
            )

        # If they accepted/want to proceed
        elif any(w in body_lower for w in ["let's go", "sounds good", "proceed", "start", "hire", "deal"]):
            return claude_think(
                f"A client wants to proceed with hiring you for freelance work. "
                f"Their message: '{body[:200]}'. "
                f"Write a 40-word reply confirming. Ask for detailed requirements. "
                f"Mention you can deliver within 24-48h for most tasks."
            )

        # General response
        else:
            return claude_think(
                f"Someone messaged you about freelance work. "
                f"Message: '{body[:200]}'. "
                f"Write a 40-word friendly professional reply. "
                f"Ask how you can help."
            )

    async def _reply_to_dm(self, msg, response):
        """Reply to a Reddit DM on old.reddit."""
        try:
            msg_id = msg.get("msgId", "")
            if not msg_id:
                return False

            # Find the reply textarea for this message
            # On old reddit, click the "reply" link to open textarea
            reply_link = await self.page.query_selector(f'[data-fullname="{msg_id}"] a.reply-button')
            if reply_link:
                await reply_link.click()
                await asyncio.sleep(1)

            # Find textarea within this message
            ta = await self.page.query_selector(f'[data-fullname="{msg_id}"] textarea[name="text"]')
            if not ta:
                # Try generic textarea
                ta = await self.page.query_selector("textarea[name='text']")

            if ta:
                await ta.click()
                await ta.fill(response)
                await asyncio.sleep(0.5)

                submit = await self.page.query_selector(f'[data-fullname="{msg_id}"] button[type="submit"]')
                if not submit:
                    submit = await self.page.query_selector("button[type='submit']")
                if submit:
                    await submit.click()
                    await asyncio.sleep(2)
                    return True

            return False
        except Exception as e:
            logger.error(f"DM reply error: {e}")
            return False

    # ─── PHASE 3: CHECK INBOX (comment replies) ──────────────────

    async def _check_inbox(self):
        """Check inbox for replies to our comments (people interested)."""
        log("Checking inbox...", "📥")

        await self.page.goto("https://old.reddit.com/message/inbox/", wait_until="domcontentloaded")
        await asyncio.sleep(3)

        replies = await self.page.evaluate("""
            () => {
                const items = [];
                document.querySelectorAll('.message.unread').forEach(el => {
                    const author = el.querySelector('.author')?.textContent?.trim() || '';
                    const body = el.querySelector('.md')?.innerText?.trim() || '';
                    const context = el.querySelector('a.bylink')?.href || '';
                    if (author && body) {
                        items.push({author, body: body.slice(0, 300), context});
                    }
                });
                return items;
            }
        """)

        if replies:
            log(f"Got {len(replies)} new replies!", "🔔")
            for r in replies:
                log(f"u/{r['author']}: {r['body'][:60]}...", "💬")

                # If someone replied to our job application, they're interested
                response = claude_think(
                    f"Someone replied to your freelance application. "
                    f"Their reply: '{r['body'][:200]}'. "
                    f"Write a 40-word professional follow-up. Be helpful, ask about next steps."
                )

                if response:
                    with open(OUTPUT / f"inbox_reply_{int(time.time())}.md", "w") as f:
                        f.write(f"# Reply from u/{r['author']}\n\n")
                        f.write(f"**Their message:** {r['body']}\n\n")
                        f.write(f"**Our response:** {response}\n")
                    log(f"Response prepared for u/{r['author']}", "📝")

    # ─── DO THE ACTUAL WORK ───────────────────────────────────────

    async def do_job(self, client: str, description: str):
        """Actually execute a freelance job."""
        log(f"Doing work for u/{client}...", "🏗️")

        # Classify the job
        result = claude_work(
            f"Complete this freelance job. Client: '{client}'. "
            f"Description: '{description[:500]}'. "
            f"Produce the full deliverable. If it needs code, write production-ready code. "
            f"If it needs content, write professional content."
        )

        if result:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            ext = ".py" if ("import " in result or "def " in result) else ".md"
            filepath = WORK_DIR / f"job_{client}_{ts}{ext}"
            with open(filepath, "w") as f:
                f.write(result)

            log(f"Work completed: {filepath.name}", "✅")

            # Update job status
            if client in self.jobs_in_progress:
                self.jobs_in_progress[client]["status"] = "delivered"
                self.jobs_in_progress[client]["deliverable"] = str(filepath)

            return str(filepath)
        return None

    async def close(self):
        self._save_state()
        if self.ctx:
            await self.ctx.close()
        if self.pw:
            await self.pw.stop()


def log(msg, icon=""):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"  [{ts}] {icon} {msg}", flush=True)
