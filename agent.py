#!/usr/bin/env python3
"""
MoneyBot v7 — Autonomous Multi-Agent Money System

Architecture:
  ┌─────────────┐
  │   SCANNER   │ → Finds opportunities (trends, jobs, gaps, demands)
  └──────┬──────┘
         ▼
  ┌─────────────┐
  │  EVALUATOR  │ → Scores ideas: demand × feasibility × speed ÷ competition
  └──────┬──────┘
         ▼
  ┌─────────────┐
  │  EXECUTOR   │ → Builds, deploys, sends, publishes
  └──────┬──────┘
         ▼
  ┌─────────────┐
  │   CRITIC    │ → Measures results, updates strategy, kills losers
  └──────┬──────┘
         ▼
  ┌─────────────┐
  │   MEMORY    │ → What worked, what failed, why, market state
  └─────────────┘

Revenue streams (parallel):
  A. Freelance services  → Reddit/email outreach (highest $/hr)
  B. Digital products    → Stripe store (passive, needs traffic)
  C. Micro-SaaS API     → Pay-per-call (passive, needs marketing)
  D. Lead generation     → Find clients for agencies (referral fees)
  E. Content + affiliate → SEO articles with affiliate links
"""

import asyncio
import subprocess
import json
import os
import sys
import time
import signal
import re
import tempfile
import hashlib
import concurrent.futures
from datetime import datetime, timedelta
from pathlib import Path
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).parent))
from dotenv import load_dotenv
load_dotenv()

# ─── CONFIG ───────────────────────────────────────────────────────
CLAUDE = "/Users/HUGOMORICEAU/.local/bin/claude"
SSH_KEY = "/Users/HUGOMORICEAU/my_key.pem"
SERVER = "213.199.60.210"
BREVO_KEY = os.getenv("BREVO_API_KEY", "")
STRIPE_KEY = os.getenv("STRIPE_SECRET_KEY", "")
BASE = Path(__file__).parent
OUTPUT = BASE / "output"
OUTPUT.mkdir(exist_ok=True)
MEMORY_FILE = OUTPUT / "agent_memory.json"
LOG_FILE = Path("/tmp/moneybot.log")


# ─── UTILITIES ────────────────────────────────────────────────────

def log(msg, icon=""):
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"  [{ts}] {icon} {msg}"
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a") as f:
            f.write(line + "\n")
    except:
        pass

def cmd(c, timeout=30):
    try:
        r = subprocess.run(c, shell=True, capture_output=True, text=True, timeout=timeout)
        return (r.stdout + r.stderr).strip()[:3000]
    except:
        return ""

def ssh(c, timeout=20):
    return cmd(f"ssh -i {SSH_KEY} -o ConnectTimeout=5 root@{SERVER} {repr(c)}", timeout)

def ai(prompt, timeout=60):
    """Ask Claude to generate text. Returns string."""
    try:
        r = subprocess.run(
            [CLAUDE, "-p", prompt, "--output-format", "text", "--model", "haiku"],
            capture_output=True, text=True, timeout=timeout)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except:
        pass
    return ""

def email(to, subject, body_html):
    if not BREVO_KEY:
        return False
    try:
        import httpx
        r = httpx.post("https://api.brevo.com/v3/smtp/email",
            headers={"api-key": BREVO_KEY, "Content-Type": "application/json"},
            json={"sender": {"name": "Hugo Moriceau", "email": "hugo@foncier365.com"},
                  "to": [{"email": to}], "subject": subject, "htmlContent": body_html}, timeout=15)
        return r.status_code in (200, 201)
    except:
        return False

async def browser_action(fn):
    """Run a Playwright sync function in a thread (avoids async conflict)."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, fn)


# ─── MEMORY — Persistent learning across cycles ──────────────────

class Memory:
    def __init__(self):
        self.data = self._load()

    def _load(self):
        if MEMORY_FILE.exists():
            try:
                with open(MEMORY_FILE) as f:
                    return json.load(f)
            except:
                pass
        return {
            "cycle": 0,
            "revenue": 0.0,
            "opportunities": [],      # Scored & ranked opportunities
            "active_streams": {},     # Revenue streams and their status
            "experiments": [],        # A/B tests and results
            "wins": [],              # What made money (with context)
            "losses": [],            # What failed (with reason)
            "contacts": {            # People we've reached out to
                "emails_sent": [],
                "reddit_dms": [],
                "replies_received": [],
            },
            "products": [],          # Products created with IDs
            "market_intel": {},      # Trends, gaps, demands observed
            "daily_log": [],         # What happened each cycle
            "strategy_scores": {     # Score each strategy over time
                "freelance": {"attempts": 0, "revenue": 0, "score": 50},
                "products": {"attempts": 0, "revenue": 0, "score": 50},
                "api": {"attempts": 0, "revenue": 0, "score": 50},
                "leads": {"attempts": 0, "revenue": 0, "score": 50},
                "content": {"attempts": 0, "revenue": 0, "score": 50},
            },
        }

    def save(self):
        with open(MEMORY_FILE, "w") as f:
            json.dump(self.data, f, indent=2, default=str)

    def log_action(self, action, result, revenue=0):
        entry = {"action": action, "result": result, "revenue": revenue,
                 "time": datetime.now().isoformat()}
        self.data["daily_log"].append(entry)
        self.data["daily_log"] = self.data["daily_log"][-100:]  # Keep last 100
        if revenue > 0:
            self.data["wins"].append(entry)
        elif result == "fail":
            self.data["losses"].append(entry)
            self.data["losses"] = self.data["losses"][-50:]
        self.save()

    def update_strategy_score(self, strategy, success, revenue=0):
        s = self.data["strategy_scores"].get(strategy, {"attempts": 0, "revenue": 0, "score": 50})
        s["attempts"] += 1
        s["revenue"] += revenue
        # Exponential moving average: +10 for success, -5 for fail
        s["score"] = min(100, max(0, s["score"] + (10 if success else -5)))
        self.data["strategy_scores"][strategy] = s
        self.save()

    def best_strategies(self):
        """Return strategies ranked by score."""
        return sorted(self.data["strategy_scores"].items(),
                      key=lambda x: x[1]["score"], reverse=True)


# ─── SCANNER — Find opportunities ────────────────────────────────

async def scan_reddit_jobs(mem):
    """Scan Reddit for remote dev jobs."""
    import httpx
    headers = {"User-Agent": "MoneyBot/1.0"}
    subs = ["forhire", "freelance_forhire", "remotejs", "remotepython", "hiring"]

    good = ["developer", "python", "node", "react", "full-stack", "backend", "frontend",
            "software", "api", "bot", "automation", "ai ", "solidity", "web app",
            "scraping", "django", "fastapi", "typescript", "smart contract", "playwright"]
    bad = ["tiktok", "instagram", "designer", "photoshop", "survey", "driver", "warehouse",
           "physical", "on-site", "voice actor", "photographer", "model", "youtube",
           "visit websites", "sign up", "rent your", "gaming", "onlyfans", "casino",
           "mlm", "wise account", "simple tasks", "no experience", "training provided",
           "content creator", "social media manager", "video edit", "customer success",
           "aged account", "background player", "transcription", "captcha"]

    jobs = []
    for sub in subs:
        try:
            r = httpx.get(f"https://www.reddit.com/r/{sub}/new.json?limit=25",
                         headers=headers, timeout=15, follow_redirects=True)
            if r.status_code != 200:
                continue
            for p in r.json().get("data", {}).get("children", []):
                d = p.get("data", {})
                title, text, author = d.get("title", ""), d.get("selftext", ""), d.get("author", "")
                combined = (title + " " + text).lower()
                if not any(t in title.lower() for t in ["hiring", "looking for", "need a dev"]):
                    continue
                if any(b in combined for b in bad):
                    continue
                if not any(g in combined for g in good):
                    continue
                if author in mem.data["contacts"]["reddit_dms"]:
                    continue
                budget = re.findall(r'\$[\d,]+(?:[-/][\d,]+)?(?:/hr|/hour|/week|/month)?', title + text)
                emails_found = re.findall(r'[\w.+-]+@[\w-]+\.[\w.]+', text)
                jobs.append({
                    "type": "reddit_job", "author": author, "title": title[:120],
                    "budget": budget[:2], "emails": emails_found,
                    "text": text[:300], "sub": sub,
                })
        except:
            pass
    return jobs


async def scan_trends(mem):
    """Scan for trending topics/demands that could be monetized."""
    # Use Claude to analyze what's trending
    analysis = ai("""List 3 specific things people are searching for RIGHT NOW that a developer could monetize.
Format: JSON array [{"topic":"...", "demand":"high/medium", "how_to_monetize":"...", "estimated_revenue":"$X/month"}]
Focus on: tools, templates, APIs, automations people would pay for.
Output ONLY the JSON array.""")

    trends = []
    if analysis and "[" in analysis:
        try:
            clean = analysis[analysis.find("["):analysis.rfind("]")+1]
            trends = json.loads(clean)
        except:
            pass
    return trends


# ─── EVALUATOR — Score and rank opportunities ────────────────────

def evaluate_opportunity(opp, mem):
    """Score an opportunity: demand × feasibility × speed ÷ competition. Returns 0-100."""
    score = 50  # Base

    if opp.get("type") == "reddit_job":
        # Higher score for jobs with budget mentioned
        if opp.get("budget"):
            try:
                # Extract dollar amount
                amt = int(re.sub(r'[^\d]', '', opp["budget"][0]))
                if amt >= 50:
                    score += 20  # Good pay
                elif amt >= 20:
                    score += 10
            except:
                pass
        # Higher for matching our exact skills
        title = (opp.get("title", "") + " " + opp.get("text", "")).lower()
        skill_matches = sum(1 for s in ["python", "node", "react", "api", "solidity", "ai"]
                          if s in title)
        score += skill_matches * 5
        # Lower for old posts or "for hire" (not hiring)
        if "for hire" in opp.get("title", "").lower():
            score -= 30
        # Bonus for having email (easier to reach)
        if opp.get("emails"):
            score += 15

    elif opp.get("type") == "trend":
        if opp.get("demand") == "high":
            score += 20
        if "api" in opp.get("how_to_monetize", "").lower():
            score += 10  # APIs are our strength

    return max(0, min(100, score))


# ─── EXECUTOR — Do the work ──────────────────────────────────────

async def execute_freelance_outreach(job, mem):
    """Send a proposal for a Reddit job."""
    author = job["author"]
    title = (job.get("title", "") + " " + job.get("text", "")).lower()

    # Build targeted message based on job requirements
    skills = []
    if "python" in title: skills.append("Python")
    if "node" in title or "javascript" in title: skills.append("Node.js")
    if "react" in title: skills.append("React")
    if "solidity" in title or "web3" in title: skills.append("Solidity")
    if "ai" in title or "ml" in title: skills.append("AI/ML")
    if "api" in title: skills.append("APIs")
    if "playwright" in title or "scraping" in title: skills.append("Web scraping")
    if not skills:
        skills = ["Python", "Node.js", "React"]

    msg = (f"Hi! {', '.join(skills[:3])} dev here, 5+ yrs production experience. "
           f"Built foncier365.com (Node.js, Stripe payments), "
           f"oraclbet.com (Solidity, Chainlink, 2200+ markets), "
           f"swiss-quant.ch (Python, real-time data). "
           f"Remote, available now. Happy to discuss!")

    # Try email first if available
    if job.get("emails"):
        addr = job["emails"][0]
        if addr not in mem.data["contacts"]["emails_sent"]:
            html = f"""<div style="font-family:Arial;line-height:1.6;color:#333;max-width:600px">
<p>{msg}</p>
<p>Hugo Moriceau<br>Full-Stack & AI Developer<br>
<a href="https://foncier365.com">foncier365.com</a> | <a href="https://oraclbet.com">oraclbet.com</a></p></div>"""
            ok = email(addr, f"Re: {job['title'][:60]}", html)
            if ok:
                mem.data["contacts"]["emails_sent"].append(addr)
                log(f"Email → {addr}", "📧")
                return True

    # Otherwise Reddit chat via browser
    def _send():
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp("http://localhost:9222")
            ctx = browser.contexts[0]
            page = ctx.new_page()
            page.goto(f"https://www.reddit.com/user/{author}", timeout=15000)
            time.sleep(3)
            btn = page.locator('text=Démarrer la discussion')
            if btn.count() == 0:
                btn = page.locator('text=Start Chat')
            if btn.count() == 0:
                page.close()
                return False
            btn.first.click()
            time.sleep(3)
            inp = page.locator('textarea[placeholder="Message"]')
            if inp.count() == 0:
                inp = page.locator('textarea')
            if inp.count() == 0:
                page.close()
                return False
            inp.first.click()
            time.sleep(0.3)
            inp.first.fill(msg)
            time.sleep(0.5)
            send = page.locator('button[aria-label*="Envoyer"], button[aria-label*="Send"]')
            if send.count() > 0:
                for b in send.all():
                    if b.is_visible():
                        b.click()
                        break
            else:
                inp.first.press("Enter")
            time.sleep(2)
            page.close()
            return True

    try:
        ok = await browser_action(_send)
        if ok:
            mem.data["contacts"]["reddit_dms"].append(author)
            log(f"Reddit DM → u/{author}", "💬")
            return True
    except Exception as e:
        log(f"DM fail u/{author}: {str(e)[:40]}", "❌")

    return False


async def execute_check_revenue(mem):
    """Check Stripe for payments."""
    try:
        r = cmd(f"""python3 -c "
import stripe, json
stripe.api_key = '{STRIPE_KEY}'
charges = stripe.Charge.list(limit=10)
paid = [c for c in charges.data if c.paid and c.status == 'succeeded']
total = sum(c.amount for c in paid) / 100
recent = [dict(amount=c.amount/100, email=str(c.billing_details.email), time=c.created) for c in paid[:5]]
print(json.dumps(dict(total=total, count=len(paid), recent=recent)))
" """)
        data = json.loads(r)
        mem.data["revenue"] = data.get("total", 0)
        return data
    except:
        return {"total": 0, "count": 0, "recent": []}


async def execute_check_email_stats(mem):
    """Check email open/click stats from Brevo."""
    try:
        import httpx
        r = httpx.get("https://api.brevo.com/v3/smtp/statistics/events?limit=30&sort=desc",
            headers={"api-key": BREVO_KEY}, timeout=10)
        if r.status_code == 200:
            events = r.json().get("events", [])
            opens = set(e["email"] for e in events if e.get("event") == "opened")
            bounces = set(e["email"] for e in events if e.get("event") == "hardBounces")
            return {"opens": list(opens), "bounces": list(bounces)}
    except:
        pass
    return {"opens": [], "bounces": []}


# ─── CRITIC — Evaluate results, update scores ────────────────────

def critic_evaluate(mem):
    """Look at what happened and update strategy scores."""
    revenue = mem.data.get("revenue", 0)
    total_emails = len(mem.data["contacts"]["emails_sent"])
    total_dms = len(mem.data["contacts"]["reddit_dms"])
    total_products = len(mem.data.get("products", []))

    log(f"CRITIC: Revenue EUR {revenue:.2f} | {total_emails} emails | {total_dms} DMs | {total_products} products", "🔍")

    # Strategy ranking
    ranked = mem.best_strategies()
    ranking_str = " > ".join(k + "(" + str(v["score"]) + ")" for k, v in ranked)
    log(f"Strategy ranking: {ranking_str}", "📊")

    # If no revenue after many attempts, lower scores faster
    cycle = mem.data.get("cycle", 0)
    if cycle > 10 and revenue == 0:
        # Penalize strategies that have been tried many times with no result
        for name, s in mem.data["strategy_scores"].items():
            if s["attempts"] > 5 and s["revenue"] == 0:
                s["score"] = max(10, s["score"] - 2)

    mem.save()


# ─── MAIN AGENT LOOP ─────────────────────────────────────────────

async def main():
    print("""
╔══════════════════════════════════════════════════════════════╗
║  MoneyBot v7 — Autonomous Multi-Agent System                ║
║                                                              ║
║  SCAN → EVALUATE → EXECUTE → MEASURE → LEARN → REPEAT       ║
║                                                              ║
║  Streams: Freelance | Products | API | Leads | Content       ║
╚══════════════════════════════════════════════════════════════╝
""", flush=True)

    mem = Memory()

    running = True
    def stop(s, f):
        nonlocal running
        running = False
    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)

    while running:
        mem.data["cycle"] += 1
        cycle = mem.data["cycle"]
        cycle_start = datetime.now()

        log(f"{'='*55}", "")
        log(f"CYCLE #{cycle} — {cycle_start.strftime('%Y-%m-%d %H:%M')}", "🔄")
        log(f"{'='*55}", "")

        # ── PHASE 1: MEASURE (check what happened since last cycle) ──
        log("Phase 1: MEASURE", "📊")
        revenue_data = await execute_check_revenue(mem)
        email_stats = await execute_check_email_stats(mem)

        if revenue_data.get("total", 0) > 0:
            log(f"💰 REVENUE: EUR {revenue_data['total']:.2f}!", "💰")
        if email_stats.get("opens"):
            log(f"Email opens: {', '.join(email_stats['opens'][:3])}", "👀")

        # ── PHASE 2: SCAN (find new opportunities) ──
        log("Phase 2: SCAN", "🔍")
        opportunities = []

        # Scan Reddit for jobs
        reddit_jobs = await scan_reddit_jobs(mem)
        opportunities.extend(reddit_jobs)
        log(f"Reddit: {len(reddit_jobs)} dev jobs found", "📋")

        # ── PHASE 3: EVALUATE (score & rank) ──
        log("Phase 3: EVALUATE", "⚖️")
        scored = [(evaluate_opportunity(opp, mem), opp) for opp in opportunities]
        scored.sort(key=lambda x: -x[0])  # Best first

        top5 = scored[:5]
        for score, opp in top5:
            log(f"  Score {score}: {opp.get('title', opp.get('topic', '?'))[:60]}", "")

        # ── PHASE 4: EXECUTE (act on best opportunities) ──
        log("Phase 4: EXECUTE", "⚡")

        # Get strategy ranking to decide priority
        ranked_strategies = mem.best_strategies()
        best_strategy = ranked_strategies[0][0] if ranked_strategies else "freelance"

        # A. FREELANCE — always try top Reddit jobs
        jobs_to_try = [opp for score, opp in top5 if opp.get("type") == "reddit_job" and score >= 40]
        dm_sent = 0
        for job in jobs_to_try[:3]:  # Max 3 per cycle
            ok = await execute_freelance_outreach(job, mem)
            if ok:
                dm_sent += 1
                mem.update_strategy_score("freelance", True)
                mem.log_action(f"outreach:{job['author']}", "sent")
            else:
                mem.update_strategy_score("freelance", False)
                mem.log_action(f"outreach:{job['author']}", "fail")
            await asyncio.sleep(15)  # Rate limit

        if dm_sent:
            log(f"Sent {dm_sent} proposals", "📨")

        # ── PHASE 5: CRITIC (evaluate & learn) ──
        log("Phase 5: CRITIC", "🧠")
        critic_evaluate(mem)

        # ── STATUS ──
        total_emails = len(mem.data["contacts"]["emails_sent"])
        total_dms = len(mem.data["contacts"]["reddit_dms"])
        elapsed = (datetime.now() - cycle_start).seconds

        print(f"""
╔══════════════════════════════════════════════════════════════╗
║  MoneyBot v7 — Cycle #{cycle} ({elapsed}s)
║──────────────────────────────────────────────────────────────║
║  💰 Revenue:     EUR {mem.data['revenue']:>10.2f}
║  📧 Emails:      {total_emails:>10}
║  💬 Reddit DMs:  {total_dms:>10}
║  🔍 Jobs found:  {len(reddit_jobs):>10}
║  📊 Best strat:  {ranked_strategies[0][0]:>10} (score: {ranked_strategies[0][1]['score']})
║  ⏭  Next cycle:  10 minutes
╚══════════════════════════════════════════════════════════════╝""", flush=True)

        mem.save()

        # Wait 10 minutes
        for _ in range(60):
            if not running:
                break
            await asyncio.sleep(10)

    mem.save()
    log("Agent stopped.", "🛑")


if __name__ == "__main__":
    asyncio.run(main())
