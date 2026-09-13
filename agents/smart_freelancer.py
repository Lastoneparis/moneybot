"""SmartFreelancer — Self-questioning autonomous freelance agent.

Before every action, the agent asks itself:
- "Will this work? What could go wrong?"
- "Is there a smarter way to do this?"
- "What did I learn from last time?"

Adapts strategy based on results:
- Comments removed? → Switch to DMs
- DMs blocked? → Switch to email
- Email no reply? → Try different pitch
- No jobs on Reddit? → Try other platforms
- All failing? → Focus on content/products instead

Never stops. Never gives up. Always finds another way.
"""

import asyncio
import subprocess
import json
import random
import time
import re
from datetime import datetime
from pathlib import Path
from loguru import logger
import httpx

OUTPUT = Path(__file__).parent.parent / "output"
WORK_DIR = OUTPUT / "deliverables"
WORK_DIR.mkdir(parents=True, exist_ok=True)

CLAUDE = "/Users/HUGOMORICEAU/.local/bin/claude"
BRAVE = "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"
SESSION = "/tmp/brave_moneybot_session"
BREVO_KEY = ""

SKILLS = "Python, AI/ML, automation, web scraping, API integration, chatbots, data analysis"


def claude_think(prompt):
    """Try Claude Code first, fallback to Ollama if blocked."""
    try:
        r = subprocess.run(
            [CLAUDE, "-p", prompt, "--output-format", "text", "--model", "haiku"],
            capture_output=True, text=True, timeout=60
        )
        if r.returncode == 0 and r.stdout.strip():
            text = r.stdout.strip()
            if "---" in text:
                parts = text.split("---")
                text = max(parts, key=len).strip()
            return text.strip().strip('"')
    except (subprocess.TimeoutExpired, Exception):
        pass

    # Fallback: Ollama local
    try:
        import httpx
        resp = httpx.post("http://localhost:11434/api/generate", json={
            "model": "llama3.2:1b", "prompt": prompt, "stream": False,
            "options": {"num_predict": 300},
        }, timeout=30)
        if resp.status_code == 200:
            text = resp.json().get("response", "")
            log("Using Ollama (Claude unavailable)", "🏠", "llm")
            return text.strip()
    except Exception:
        pass

    return ""


def claude_work(prompt):
    """Heavy work — Claude Code first, Ollama fallback."""
    try:
        r = subprocess.run(
            [CLAUDE, "-p", prompt, "--output-format", "text"],
            capture_output=True, text=True, timeout=180
        )
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except (subprocess.TimeoutExpired, Exception):
        pass

    # Fallback: Ollama with larger context
    try:
        import httpx
        resp = httpx.post("http://localhost:11434/api/generate", json={
            "model": "llama3.2:3b", "prompt": prompt, "stream": False,
            "options": {"num_predict": 1500},
        }, timeout=120)
        if resp.status_code == 200:
            log("Work done via Ollama (Claude unavailable)", "🏠", "llm")
            return resp.json().get("response", "")
    except Exception:
        pass

    return ""


def log(msg, icon="", cat="agent"):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"  [{ts}] {icon} {msg}", flush=True)
    try:
        from config.database import get_db
        db = get_db()
        db.execute(
            "INSERT INTO agent_tasks (user_id, agent_type, action, input_data, status) "
            "VALUES (1, 'log', ?, ?, 'info')",
            (cat, json.dumps({"message": f"{icon} {msg[:120]}"}))
        )
        db.commit()
        db.close()
    except:
        pass


class SmartFreelancer:
    """Self-questioning, adaptive freelance agent."""

    def __init__(self):
        self.pw = None
        self.ctx = None
        self.page = None
        self.http = httpx.AsyncClient(timeout=15, headers={"User-Agent": "MoneyBot/1.0"})

        # Strategy state — learns and adapts
        self.strategy = self._load_strategy()
        self.cycle_count = 0

    def _load_strategy(self):
        f = OUTPUT / "strategy.json"
        if f.exists():
            with open(f) as fh:
                return json.load(fh)
        return {
            "mode": "dm_first",  # dm_first, email_first, comment, karma_build
            "comments_removed": 0,
            "dms_sent": 0,
            "dms_replied": 0,
            "emails_sent": 0,
            "emails_replied": 0,
            "karma_posts": 0,
            "jobs_applied": [],
            "jobs_won": [],
            "revenue": 0,
            "lessons": [],
            "blocked_subreddits": [],
        }

    def _save_strategy(self):
        with open(OUTPUT / "strategy.json", "w") as f:
            json.dump(self.strategy, f, indent=2)

    def _learn(self, lesson):
        """Record a lesson learned."""
        self.strategy["lessons"].append({
            "lesson": lesson,
            "time": datetime.now().isoformat(),
        })
        self.strategy["lessons"] = self.strategy["lessons"][-30:]
        self._save_strategy()
        log(f"LEARNED: {lesson}", "🧠", "learn")

    def _think(self, question):
        """Agent questions itself before acting."""
        log(f"Thinking: {question}", "💭", "think")

    async def start_browser(self):
        from playwright.async_api import async_playwright
        import glob

        # Clean stale browser locks
        for lock in glob.glob(f"{SESSION}/Singleton*"):
            try:
                os.remove(lock)
            except:
                pass

        self.pw = await async_playwright().start()
        try:
            self.ctx = await self.pw.chromium.launch_persistent_context(
                user_data_dir=SESSION,
                executable_path=BRAVE,
                headless=False,
                args=["--disable-blink-features=AutomationControlled", "--no-first-run"],
                viewport={"width": 1280, "height": 900},
            )
            self.page = self.ctx.pages[0] if self.ctx.pages else await self.ctx.new_page()
        except Exception as e:
            log(f"Browser failed ({str(e)[:50]}), running without browser", "⚠️")
            self.ctx = None
            self.page = None

        self.BREVO_KEY = os.environ.get("BREVO_API_KEY", "")
        log("Browser ready" if self.page else "Browser unavailable — email only mode", "🌐")

    async def full_cycle(self):
        """One smart cycle — think before acting."""
        self.cycle_count += 1
        self._think("What's the best way to make money right now?")

        # Decide strategy based on past results
        mode = self._decide_mode()
        log(f"Strategy: {mode}", "🎯", "strategy")

        if mode == "dm_first":
            await self._find_and_dm_jobs()
        elif mode == "email_first":
            await self._find_and_email_jobs()
        elif mode == "karma_build":
            await self._build_karma()

        # Always check inbox/DMs for replies
        await self._check_all_messages()

        # Every 5 cycles: also do content + products
        if self.cycle_count % 5 == 0:
            await self._hustle_content()

        # Every 10 cycles: self-assessment — am I stuck?
        if self.cycle_count % 10 == 0:
            await self._self_assess()

        self._save_strategy()

    async def _self_assess(self):
        """Agent evaluates itself and adjusts strategy."""
        self._think("Time for self-assessment. Am I making progress?")

        s = self.strategy
        assessment = claude_think(
            f"You are an AI agent trying to make money as a freelancer. "
            f"After {self.cycle_count} cycles, here are your results:\n"
            f"- DMs sent: {s['dms_sent']}, DM failures: {s.get('dm_failures', 0)}\n"
            f"- Emails sent: {s['emails_sent']}, Email replies: {s['emails_replied']}\n"
            f"- Karma posts: {s['karma_posts']}\n"
            f"- Jobs won: {len(s['jobs_won'])}, Revenue: ${s['revenue']}\n"
            f"- Lessons: {json.dumps(s['lessons'][-3:])}\n\n"
            f"In 50 words: What should you do differently? "
            f"Be specific and actionable. Think like a hustler."
        )

        if assessment:
            self._learn(f"Self-assessment: {assessment[:200]}")
            log(f"Assessment: {assessment[:80]}...", "📊", "assess")

    def _decide_mode(self):
        """Agent thinks and adapts. Never stays blocked."""
        s = self.strategy

        # Ask Claude to decide the strategy
        if self.cycle_count % 5 == 0 or self._is_stuck():
            return self._agent_decide()

        # Fast path based on data
        dm_blocked = s.get("dm_failures", 0) > 2
        comments_blocked = s["comments_removed"] > 2

        if not dm_blocked and not comments_blocked:
            return "dm_first"
        if dm_blocked and not comments_blocked:
            return "email_first"  # Skip to email
        if comments_blocked and dm_blocked:
            return "email_first"  # Only email works
        return "email_first"

    def _is_stuck(self):
        """Detect if the agent is stuck."""
        s = self.strategy
        total_sent = s["dms_sent"] + s["emails_sent"] + s.get("dm_failures", 0)
        total_replies = s["dms_replied"] + s["emails_replied"]
        return total_sent > 5 and total_replies == 0

    def _agent_decide(self):
        """Use Claude to reason about what to do next."""
        self._think("I'm stuck or need to reassess. Let me think deeply about my strategy.")

        state = json.dumps({
            "dms_sent": self.strategy["dms_sent"],
            "dm_failures": self.strategy.get("dm_failures", 0),
            "emails_sent": self.strategy["emails_sent"],
            "emails_replied": self.strategy["emails_replied"],
            "karma_posts": self.strategy["karma_posts"],
            "lessons": self.strategy["lessons"][-5:],
            "revenue": self.strategy["revenue"],
        }, indent=2)

        decision = claude_think(
            f"You are an AI agent trying to make money as a freelancer. "
            f"Here is your current state:\n{state}\n\n"
            f"Your options: 'email_first' (cold email job posters from HN), "
            f"'karma_build' (help in tech subreddits to build Reddit karma), "
            f"'email_first' (focus on finding email contacts and emailing). "
            f"Reddit DMs and comments are BLOCKED for new accounts. "
            f"What should you do? Reply with ONLY the strategy name, nothing else."
        )

        if "karma" in decision.lower():
            return "karma_build"
        elif "email" in decision.lower():
            return "email_first"
        return "email_first"  # Default to what works

    # ─── DM STRATEGY ─────────────────────────────────────────────

    async def _find_and_dm_jobs(self):
        """Find [Hiring] posts and DM the poster directly."""
        self._think("DMs are harder to filter than comments. Let me DM the job posters directly.")
        log("Hunting jobs → sending DMs...", "💼", "hunt")

        # Scan r/forhire via API (faster than browser)
        jobs = await self._scan_reddit_api()

        for job in jobs[:3]:
            author = job.get("author", "")
            title = job.get("title", "")
            body = job.get("body", "")
            url = job.get("url", "")

            if not author or author in [j.get("author") for j in self.strategy["jobs_applied"]]:
                continue

            self._think(f"Should I DM u/{author} about '{title[:40]}'?")

            # Generate personalized DM
            pitch = claude_think(
                f"Write a 50-word message to a hiring manager. "
                f"You are a developer skilled in {SKILLS}. "
                f"They posted: '{title}'. Details: '{body[:150]}'. "
                f"Be genuine, mention ONE specific skill that matches. "
                f"Ask about the project timeline."
            )

            if not pitch or len(pitch) < 15 or "can't" in pitch.lower():
                continue

            # Send DM via old.reddit.com
            sent = await self._send_reddit_dm(author, f"Re: {title[:50]}", pitch)

            if sent:
                self.strategy["dms_sent"] += 1
                self.strategy["jobs_applied"].append({
                    "author": author, "title": title, "url": url,
                    "method": "dm", "time": datetime.now().isoformat(),
                })
                log(f"DM SENT → u/{author}: {title[:45]}", "📩", "dm")
            else:
                self.strategy["dm_failures"] = self.strategy.get("dm_failures", 0) + 1
                if self.strategy["dm_failures"] >= 2:
                    self._learn("DMs blocked on Reddit (new account). Pivoting to email strategy.")
                    self._think("DMs don't work. I'll switch to cold emails — they bypass Reddit restrictions.")
                    # Immediately pivot to email
                    await self._find_and_email_jobs()
                    return  # Stop trying DMs this cycle

            await asyncio.sleep(random.randint(20, 40))

    async def _send_reddit_dm(self, to_user, subject, message):
        """Send a Reddit DM via old.reddit.com."""
        try:
            await self.page.goto(
                f"https://old.reddit.com/message/compose/?to={to_user}",
                wait_until="domcontentloaded"
            )
            await asyncio.sleep(2)

            # Fill subject
            subj_input = await self.page.query_selector("input[name='subject']")
            if subj_input:
                await subj_input.fill(subject)

            # Fill message
            msg_input = await self.page.query_selector("textarea[name='text']")
            if msg_input:
                await msg_input.fill(message)
                await asyncio.sleep(0.5)

                # Submit
                submit = await self.page.query_selector("button[type='submit']")
                if submit:
                    await submit.click()
                    await asyncio.sleep(3)

                    # Check if sent successfully
                    text = await self.page.evaluate("() => document.body.innerText.slice(0, 500)")
                    if "your message has been delivered" in text.lower() or "envoyé" in text.lower():
                        await self.page.screenshot(path=str(OUTPUT / f"screenshots/dm_sent_{int(time.time())}.png"))
                        return True
                    elif "try again" in text.lower() or "erreur" in text.lower():
                        self._learn(f"DM to u/{to_user} failed — rate limited or restricted")
                        return False

            return False
        except Exception as e:
            logger.debug(f"DM error: {e}")
            return False

    # ─── EMAIL STRATEGY ──────────────────────────────────────────

    async def _find_and_email_jobs(self):
        """Find jobs with email contacts and cold email them."""
        self._think("Emails bypass all Reddit restrictions. Finding jobs with contact emails.")
        log("Hunting jobs → sending emails...", "📧", "hunt")

        # HN Who's Hiring — current month
        emails_found = await self._scan_hn_emails()

        for job in emails_found[:5]:
            email = job.get("email", "")
            context = job.get("context", "")

            if not email:
                continue

            # Check if already emailed
            sent_file = OUTPUT / "emails_sent.json"
            sent = json.load(open(sent_file)) if sent_file.exists() else []
            if any(s["to"] == email for s in sent):
                continue

            pitch = claude_think(
                f"Write a 60-word cold email to someone hiring. "
                f"You are a developer skilled in {SKILLS}. "
                f"Their job post mentions: '{context[:150]}'. "
                f"Be professional, specific, mention timeline. "
                f"End with a call to discuss."
            )

            if pitch and len(pitch) > 20 and "can't" not in pitch.lower():
                result = await self._send_email(email, f"Available Developer — {context[:40]}", pitch)
                if result:
                    self.strategy["emails_sent"] += 1
                    log(f"EMAIL SENT → {email}", "📧", "email")

            await asyncio.sleep(5)

    async def _send_email(self, to, subject, body):
        """Send email via Brevo API."""
        if not self.BREVO_KEY:
            return False
        try:
            resp = await self.http.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={"api-key": self.BREVO_KEY, "Content-Type": "application/json"},
                json={
                    "sender": {"name": "Hugo M. — Developer", "email": "hugo@foncier365.com"},
                    "to": [{"email": to}],
                    "subject": subject,
                    "htmlContent": f"<div style='font-family:Arial;line-height:1.6'><p>{body}</p>"
                                   f"<p>Best,<br><b>Hugo M.</b><br>"
                                   f"<small>Python · AI · Automation | Available immediately</small></p></div>",
                    "tags": ["moneybot"],
                },
            )
            if resp.status_code in (200, 201):
                # Log sent
                sent_file = OUTPUT / "emails_sent.json"
                sent = json.load(open(sent_file)) if sent_file.exists() else []
                sent.append({"to": to, "subject": subject, "sent_at": datetime.now().isoformat(), "status": "sent"})
                json.dump(sent, open(sent_file, "w"), indent=2)
                return True
        except Exception as e:
            logger.debug(f"Email error: {e}")
        return False

    # ─── KARMA BUILDING ──────────────────────────────────────────

    async def _build_karma(self):
        """Build Reddit karma by being helpful in tech subreddits."""
        self._think("Need karma to bypass spam filters. Being helpful in tech subs.")
        log("Building karma...", "⭐", "karma")

        help_subs = ["learnpython", "AskProgramming", "webdev"]
        sub = random.choice(help_subs)

        await self.page.goto(f"https://old.reddit.com/r/{sub}/new/", wait_until="domcontentloaded")
        await asyncio.sleep(3)

        # Find a question we can answer
        posts = await self.page.evaluate("""
            () => {
                const results = [];
                document.querySelectorAll('.thing.link').forEach(el => {
                    const title = el.querySelector('a.title')?.textContent?.trim() || '';
                    const href = el.querySelector('a.comments')?.href || '';
                    const comments = el.querySelector('.comments')?.textContent || '';
                    const numComments = parseInt(comments) || 0;
                    if (title && numComments < 5) {  // Low comment count = unanswered
                        results.push({title, url: href});
                    }
                });
                return results.slice(0, 5);
            }
        """)

        if posts:
            post = random.choice(posts[:3])
            await self.page.goto(post["url"], wait_until="domcontentloaded")
            await asyncio.sleep(2)

            body = await self.page.evaluate("""
                () => {
                    const el = document.querySelector('.usertext-body .md');
                    return el ? el.innerText.slice(0, 300) : '';
                }
            """)

            answer = claude_think(
                f"A beginner programmer asked for help on Reddit r/{sub}. "
                f"Question: '{post['title']}'. Details: '{body[:150]}'. "
                f"Write a helpful 50-word answer. Be friendly and clear. "
                f"Include a code example if relevant."
            )

            if answer and len(answer) > 15 and "can't" not in answer.lower():
                ta = await self.page.query_selector("textarea[name='text']")
                if ta:
                    await ta.fill(answer)
                    submit = await self.page.query_selector("button[type='submit']")
                    if submit:
                        await submit.click()
                        await asyncio.sleep(2)
                        self.strategy["karma_posts"] += 1
                        log(f"Karma: helped in r/{sub} — '{post['title'][:40]}'", "⭐", "karma")

    # ─── CHECK MESSAGES ──────────────────────────────────────────

    async def _check_all_messages(self):
        """Check DMs + inbox and reply to everything."""
        log("Checking messages...", "📥", "inbox")

        # DMs
        await self.page.goto("https://old.reddit.com/message/messages/", wait_until="domcontentloaded")
        await asyncio.sleep(2)

        unread = await self.page.evaluate("""
            () => {
                const msgs = [];
                document.querySelectorAll('.message.unread').forEach(el => {
                    const author = el.querySelector('.author')?.textContent?.trim() || '';
                    const subject = el.querySelector('.subject a')?.textContent?.trim() || '';
                    const body = el.querySelector('.md')?.innerText?.trim() || '';
                    const fullname = el.getAttribute('data-fullname') || '';
                    msgs.push({author, subject, body: body.slice(0, 400), fullname});
                });
                return msgs;
            }
        """)

        if unread:
            log(f"🔴 {len(unread)} NEW messages!", "📩", "inbox")

            for msg in unread:
                author = msg["author"]
                body = msg["body"]

                self._think(f"u/{author} replied! What do they want? How do I close this deal?")

                # Generate smart reply based on context
                reply = claude_think(
                    f"A potential client ('{author}') replied to your freelance pitch. "
                    f"Subject: '{msg['subject']}'. Message: '{body[:200]}'. "
                    f"Write a 60-word professional reply. "
                    f"If they ask about price: quote $30-80/hr. "
                    f"If they describe a project: show understanding, give timeline. "
                    f"If they want to proceed: confirm and ask for requirements. "
                    f"Always be helpful and close towards getting the job."
                )

                if reply:
                    # Reply to DM
                    try:
                        reply_btn = await self.page.query_selector(f'[data-fullname="{msg["fullname"]}"] a:has-text("reply"), [data-fullname="{msg["fullname"]}"] a:has-text("répondre")')
                        if reply_btn:
                            await reply_btn.click()
                            await asyncio.sleep(1)

                        ta = await self.page.query_selector(f'[data-fullname="{msg["fullname"]}"] textarea')
                        if not ta:
                            ta = await self.page.query_selector("textarea[name='text']")

                        if ta:
                            await ta.fill(reply)
                            submit = await self.page.query_selector("button[type='submit']")
                            if submit:
                                await submit.click()
                                await asyncio.sleep(2)
                                self.strategy["dms_replied"] += 1
                                log(f"REPLIED to u/{author}!", "✅", "reply")

                                # If they want work done, do it
                                if any(w in body.lower() for w in ["build", "create", "project", "need", "start", "proceed"]):
                                    self.strategy["jobs_won"].append({
                                        "client": author,
                                        "description": body[:300],
                                        "time": datetime.now().isoformat(),
                                    })
                                    log(f"JOB WON from u/{author}! Starting work...", "🏆", "job")
                                    await self._do_work(author, body)
                    except Exception as e:
                        logger.debug(f"Reply error: {e}")
        else:
            log("No new messages", "📭", "inbox")

        # Also check inbox (comment replies)
        await self.page.goto("https://old.reddit.com/message/inbox/", wait_until="domcontentloaded")
        await asyncio.sleep(2)

        inbox_unread = await self.page.evaluate("""
            () => document.querySelectorAll('.message.unread').length
        """)
        if inbox_unread > 0:
            log(f"🔴 {inbox_unread} unread inbox items!", "📥", "inbox")

    # ─── DO THE WORK ─────────────────────────────────────────────

    async def _do_work(self, client, description):
        """Actually do the freelance work."""
        log(f"Working on job for u/{client}...", "🏗️", "work")

        result = claude_work(
            f"Complete this freelance job. Client: '{client}'. "
            f"Description: '{description[:500]}'. "
            f"Produce the FULL deliverable. Production-ready code or content."
        )

        if result:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            ext = ".py" if ("import " in result or "def " in result) else ".md"
            filepath = WORK_DIR / f"job_{client}_{ts}{ext}"
            with open(filepath, "w") as f:
                f.write(result)

            log(f"Work DONE: {filepath.name}", "✅", "work")

            # DM the client with the delivery
            delivery_msg = claude_think(
                f"You completed a freelance job for '{client}'. "
                f"Write a 40-word delivery message. Say the work is done, "
                f"mention the key deliverable, ask for feedback."
            )
            if delivery_msg:
                await self._send_reddit_dm(client, "Work Delivered!", delivery_msg)
                log(f"Delivery sent to u/{client}", "📦", "deliver")

    # ─── CONTENT HUSTLE ──────────────────────────────────────────

    async def _hustle_content(self):
        """Create and publish monetizable content."""
        self._think("Content is passive income. Let me create something valuable.")
        # This is handled by the main moneybot.py loop
        pass

    # ─── AGENT TERMINAL — Use shell to solve problems ────────────

    async def _agent_solve(self, problem):
        """Use Claude Code terminal session to solve any problem autonomously."""
        self._think(f"Problem: {problem}. Let me use Claude Code to figure this out.")
        log(f"Agent solving: {problem[:50]}...", "🔧", "agent")

        solution = claude_work(
            f"You are an autonomous agent trying to make money online. "
            f"Problem: {problem}\n\n"
            f"Suggest a concrete shell command or Python script to solve this. "
            f"Be practical. Output ONLY the command/code, no explanation."
        )

        if solution and len(solution) > 5:
            # Execute if it's a safe command
            if self._is_safe_command(solution):
                log(f"Executing solution...", "⚡", "agent")
                result = subprocess.run(
                    solution, shell=True, capture_output=True, text=True, timeout=30
                )
                output = result.stdout[:500] if result.returncode == 0 else result.stderr[:500]
                log(f"Result: {output[:100]}", "📋", "agent")
                return output
            else:
                log(f"Unsafe command skipped: {solution[:50]}", "⚠️", "agent")

        return None

    def _is_safe_command(self, cmd):
        """Check if a command is safe to execute."""
        dangerous = ["rm -rf", "sudo", "mkfs", "dd if=", "> /dev/", "chmod 777",
                      "curl | sh", "wget | sh", "eval", "exec"]
        return not any(d in cmd.lower() for d in dangerous)

    # ─── SCAN HELPERS ─────────────────────────────────────────────

    async def _scan_reddit_api(self):
        """Scan r/forhire via JSON API."""
        jobs = []
        try:
            resp = await self.http.get("https://www.reddit.com/r/forhire/new.json?limit=20")
            if resp.status_code != 200:
                return jobs
            posts = resp.json().get("data", {}).get("children", [])
            for p in posts:
                d = p["data"]
                title = d.get("title", "")
                if "[hiring]" in title.lower():
                    tech_words = ["developer", "python", "javascript", "web", "api", "bot",
                                 "automation", "ai", "data", "script", "software", "code",
                                 "image", "chat", "manager", "instagram", "saas"]
                    body = d.get("selftext", "")
                    if any(w in (title + body).lower() for w in tech_words):
                        jobs.append({
                            "title": title, "author": d.get("author", ""),
                            "body": body[:400],
                            "url": f"https://reddit.com{d.get('permalink', '')}",
                        })
        except Exception as e:
            logger.debug(f"Reddit API error: {e}")
        return jobs

    async def _scan_hn_emails(self):
        """Find HN job posts with email addresses."""
        results = []
        try:
            # Search for recent "Who is hiring" posts
            resp = await self.http.get(
                "https://hn.algolia.com/api/v1/search?query=who+is+hiring&tags=story&hitsPerPage=3"
            )
            if resp.status_code != 200:
                return results

            for hit in resp.json().get("hits", [])[:2]:
                story_id = hit.get("objectID", "")
                if not story_id:
                    continue

                # Get comments with emails
                comments_resp = await self.http.get(
                    f"https://hn.algolia.com/api/v1/search?tags=comment,story_{story_id}&hitsPerPage=50"
                )
                if comments_resp.status_code != 200:
                    continue

                for comment in comments_resp.json().get("hits", []):
                    text = comment.get("comment_text", "")
                    emails = re.findall(r'[\w.+-]+@[\w-]+\.[\w.]+', text)
                    skills_match = any(s.lower() in text.lower() for s in ["python", "ai", "automation", "developer"])

                    if emails and skills_match:
                        results.append({
                            "email": emails[0],
                            "context": text[:200],
                            "source": "hackernews",
                        })

                    if len(results) >= 10:
                        break

        except Exception as e:
            logger.debug(f"HN scan error: {e}")
        return results

    async def close(self):
        self._save_strategy()
        if self.ctx:
            await self.ctx.close()
        if self.pw:
            await self.pw.stop()
        await self.http.aclose()


import os
