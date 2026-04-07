#!/usr/bin/env python3
"""MoneyBot — Fully Autonomous Revenue Agent v3.

True daemon mode. Runs forever. Makes money by itself.
Creates its own crypto wallet. Scans, thinks, acts, earns.
No budget needed (but can use one). Does whatever it takes.
"""

import asyncio
import json
import os
import sys
import time
import signal
import random
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from dotenv import load_dotenv
load_dotenv()

from config.database import init_db, get_db
from agents.opportunity_scanner import OpportunityScanner, Opportunity
from agents.llm_engine import LLMEngine
from agents.browser_agent import BrowserAgent
from agents.distributor import DistributorAgent
from agents.freelance_hunter import FreelanceHunter
from agents.email_agent import EmailAgent
from agents.work_executor import WorkExecutor
from agents.memory import BotMemory
from tools.telegram_reporter import TelegramReporter
from tools.crypto_wallet import CryptoWallet
from setup import load_config, run_setup, CONFIG_FILE

OUTPUT_DIR = Path(__file__).parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)
LOG_FILE = Path(__file__).parent / "data" / "moneybot.log"


def log(msg: str, icon: str = "", category: str = "system"):
    """Log to stdout + database for dashboard."""
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"  [{ts}] {icon} {msg}"
    print(line, flush=True)

    # Also log to DB for dashboard live feed
    try:
        db = get_db()
        db.execute(
            "INSERT INTO agent_tasks (user_id, agent_type, action, input_data, status, created_at) "
            "VALUES (1, 'log', ?, ?, 'info', datetime('now'))",
            (category, json.dumps({"message": f"{icon} {msg}", "ts": ts}))
        )
        db.commit()
        db.close()
    except Exception:
        pass


def banner():
    print("""
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║   ███╗   ███╗ ██████╗ ███╗   ██╗███████╗██╗   ██╗           ║
║   ████╗ ████║██╔═══██╗████╗  ██║██╔════╝╚██╗ ██╔╝           ║
║   ██╔████╔██║██║   ██║██╔██╗ ██║█████╗   ╚████╔╝            ║
║   ██║╚██╔╝██║██║   ██║██║╚██╗██║██╔══╝    ╚██╔╝             ║
║   ██║ ╚═╝ ██║╚██████╔╝██║ ╚████║███████╗   ██║              ║
║   ╚═╝     ╚═╝ ╚═════╝ ╚═╝  ╚═══╝╚══════╝   ╚═╝              ║
║                                                              ║
║   AUTONOMOUS DAEMON — v3.0                                   ║
║   "I find money. I make money. I never sleep."               ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
""", flush=True)


# ─── Action categories the bot can do ─────────────────────────────────

ZERO_BUDGET_ACTIONS = [
    "scan_freelance_gigs",       # Find and apply to gigs
    "create_seo_articles",       # Write articles with affiliate links
    "create_twitter_threads",    # Viral threads that drive traffic
    "create_digital_products",   # Prompt packs, ebooks → Stripe
    "monitor_defi_yields",       # Find high-yield opportunities
    "monitor_crypto_signals",    # Detect pumps/dumps for trading signals
    "scrape_arbitrage",          # Find price differences across platforms
    "generate_proposals",        # Auto-write freelance proposals
    "create_email_templates",    # Cold email sequences for sale
    "monitor_bounties",          # Bug bounties, crypto bounties
]

BUDGET_ACTIONS = [
    "defi_yield_farming",        # Deploy capital to high-yield pools
    "crypto_spot_trading",       # Buy low, sell high on signals
    "arbitrage_execution",       # Execute cross-platform arbitrage
    "domain_flipping",           # Buy cheap domains, resell
    "ad_campaigns",              # Run ads for products
]


class MoneyBotDaemon:
    """The fully autonomous money-making agent."""

    def __init__(self, config: dict):
        self.config = config
        self.cycle = 0
        self.start_time = time.time()
        self.running = True

        # Core systems
        self.llm = LLMEngine(config)
        self.scanner = OpportunityScanner()
        self.wallet = CryptoWallet()
        self.browser = BrowserAgent(headless=True)
        self.distributor = DistributorAgent()
        self.freelance = None  # Init after browser starts
        self.emailer = EmailAgent(api_key=os.getenv("BREVO_API_KEY", ""))
        self.worker = WorkExecutor(self.llm)
        self.memory = BotMemory()
        self.stripe_links = self._load_stripe_links()
        self.telegram = TelegramReporter(
            bot_token=config.get("telegram_bot_token", ""),
            chat_id=config.get("telegram_chat_id", ""),
            frequency=config.get("telegram_frequency", "daily"),
        )

        self.scan_interval = config.get("scan_interval", 60)
        self.has_budget = config.get("card_enabled", False)

        # Track what we're doing
        self.current_action = "Initializing..."
        self.actions_log = []

    def _load_stripe_links(self) -> list[dict]:
        """Load Stripe payment links for embedding in content."""
        links_file = OUTPUT_DIR / "payment_links.txt"
        links = []
        if links_file.exists():
            for line in links_file.read_text().strip().split("\n"):
                parts = line.split("|")
                if len(parts) >= 3:
                    links.append({
                        "name": parts[0].strip(),
                        "price": parts[1].strip(),
                        "url": parts[2].strip(),
                    })
        return links

    async def startup(self):
        """Boot sequence."""
        log("Pre-flight checks...", "🔧", "startup")

        # LLM status
        providers = await self.llm.check_providers()
        for name, avail in providers.items():
            if name == "ollama_models":
                if avail:
                    log(f"Ollama models: {', '.join(avail[:3])}", "  ", "startup")
            elif isinstance(avail, bool):
                log(f"{name}: {'ready' if avail else 'offline'}", "✅" if avail else "⬜", "startup")

        # Wallet
        wallet_info = self.wallet.get_info()
        log(f"Wallet: {wallet_info['address'][:8]}...{wallet_info['address'][-6:]}", "💎", "startup")
        log(f"Deposit ETH/USDC to: {wallet_info['address']}", "📥", "startup")

        # Check wallet balances
        try:
            balances = await self.wallet.get_balances()
            for net, bal in balances.items():
                if bal.get("native", 0) > 0:
                    log(f"{net}: {bal['native']:.6f} {bal.get('native_symbol', 'ETH')}", "💰", "startup")
        except Exception:
            pass

        # Browser
        browser_ok = await self.browser.start()
        log(f"Browser (Playwright): {'ready' if browser_ok else 'failed'}", "✅" if browser_ok else "⬜", "startup")

        # Init freelance hunter with browser + LLM
        skills = self.config.get("skills", ["Python", "AI", "automation"])
        self.freelance = FreelanceHunter(self.browser, self.llm, skills)
        log(f"Freelance hunter ready (skills: {', '.join(skills[:3])})", "💼", "startup")

        log(f"Budget mode: {'Enabled' if self.has_budget else 'Zero-budget (free hustle)'}", "💳", "startup")
        log(f"Scan interval: {self.scan_interval}s", "⏰", "startup")

        await self.telegram.send_status(
            f"MoneyBot started!\nWallet: `{wallet_info['address'][:10]}...`\nMode: {'Budget' if self.has_budget else 'Zero-budget'}"
        )

    async def run_forever(self):
        """Main daemon loop — runs until killed."""
        await self.startup()
        log("LIVE! I will find money. I will make money. I never sleep.", "🚀", "startup")

        while self.running:
            try:
                await self.run_cycle()
            except Exception as e:
                log(f"Cycle error (recovering): {str(e)[:100]}", "⚠️", "error")
                await asyncio.sleep(5)

            log(f"Next scan in {self.scan_interval}s...", "⏳", "wait")
            await asyncio.sleep(self.scan_interval)

    async def run_cycle(self):
        """One full autonomous cycle."""
        self.cycle += 1
        uptime = int(time.time() - self.start_time)
        uptime_str = f"{uptime//3600}h{(uptime%3600)//60}m"

        self.current_action = "Scanning internet..."
        print(f"\n{'='*60}", flush=True)
        print(f"  🔄 CYCLE #{self.cycle} — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} (uptime: {uptime_str})", flush=True)
        print(f"{'='*60}", flush=True)

        # ─── PHASE 1: SCAN ────────────────────────────────────────
        log("Scanning all sources...", "🔍", "scan")
        opps = await self.scanner.scan_all()

        by_type = {}
        for o in opps:
            by_type.setdefault(o.action_type, []).append(o)

        log(f"Found {len(opps)} opportunities:", "📋", "scan")
        for atype, items in by_type.items():
            icons = {"apply": "💼", "create_content": "📝", "trade": "📊", "invest": "🌾", "analyze": "🔬"}
            log(f"  {icons.get(atype, '🔗')} {atype}: {len(items)}", "", "scan")

        # ─── PHASE 2: THINK — Ask LLM to prioritize ───────────────
        if opps:
            self.current_action = "Analyzing opportunities..."
            log("Analyzing best opportunities...", "🧠", "think")

            # Sort by value
            opps.sort(key=lambda x: x.estimated_value, reverse=True)
            top = opps[:8]

            # ─── PHASE 3: ACT — Execute top opportunities ─────────
            self.current_action = "Executing..."
            executed = 0

            for opp in top:
                result = await self._execute(opp)
                if result:
                    executed += 1
                    self.actions_log.append({
                        "time": datetime.now().isoformat(),
                        "action": opp.action_type,
                        "title": opp.title[:60],
                        "source": opp.source,
                        "value": opp.estimated_value,
                    })

            log(f"Executed {executed}/{len(top)} actions", "⚡", "execute")

        # ─── PHASE 4: FREELANCE HUNT — Find and apply to gigs ─────
        if self.freelance:
            self.current_action = "Hunting freelance contracts..."
            log("Hunting for freelance contracts...", "💼", "freelance")
            hunt_results = await self.freelance.hunt()
            for hr in hunt_results:
                action = hr.get("action", "?")
                title = hr.get("title", "?")[:60]
                source = hr.get("source", "?")
                email = hr.get("email", "")

                icon = "📩" if email else "📝"
                extra = f" → EMAIL: {email}" if email else ""
                log(f"{title} [{source}]{extra}", icon, "freelance")

                # Save to DB
                db = get_db()
                db.execute(
                    "INSERT INTO agent_tasks (user_id, agent_type, action, input_data, output_data, status) "
                    "VALUES (1, 'freelance', ?, ?, ?, 'submitted')",
                    (action,
                     json.dumps({"title": title, "source": source}),
                     json.dumps({"url": hr.get("url", ""), "email": email, "budget": hr.get("budget", "")}))
                )
                db.commit()
                db.close()

            # Send emails for jobs with contact info
            for hr in hunt_results:
                email = hr.get("email")
                if email and self.emailer.enabled:
                    title = hr.get("title", "Freelance opportunity")
                    # Read the proposal file
                    proposal_file = hr.get("proposal_file", "")
                    proposal_text = ""
                    if proposal_file and Path(proposal_file).exists():
                        proposal_text = Path(proposal_file).read_text()
                        # Extract just the proposal section
                        if "**My Application:**" in proposal_text:
                            proposal_text = proposal_text.split("**My Application:**")[-1].strip()
                        elif "**My Reply:**" in proposal_text:
                            proposal_text = proposal_text.split("**My Reply:**")[-1].strip()
                        elif "**Proposal:**" in proposal_text:
                            proposal_text = proposal_text.split("**Proposal:**")[-1].strip()

                    if proposal_text:
                        subject = f"Re: {title[:60]} — Available for immediate start"
                        result = await self.emailer.send_proposal(
                            to_email=email,
                            to_name=email.split("@")[0],
                            subject=subject,
                            proposal_text=proposal_text,
                            job_context=title,
                        )
                        if result.get("sent"):
                            log(f"EMAIL SENT → {email}: {subject[:40]}...", "📧", "email")
                            db = get_db()
                            db.execute(
                                "INSERT INTO agent_tasks (user_id, agent_type, action, input_data, output_data, status) "
                                "VALUES (1, 'email', 'proposal_sent', ?, ?, 'sent')",
                                (json.dumps({"to": email, "subject": subject[:80]}),
                                 json.dumps(result))
                            )
                            db.commit()
                            db.close()
                        elif result.get("skipped"):
                            log(f"Already emailed {email}, skipping", "⏭️", "email")

            fl_stats = self.freelance.get_stats()
            email_stats = self.emailer.get_stats()
            log(f"Freelance: {fl_stats['contracts_found']} found, {fl_stats['proposals_submitted']} proposals, {email_stats['total_sent']} emails sent", "📊", "freelance")

        # ─── PHASE 5: CREATE — Proactively create products ────────
        if self.cycle % 5 == 1:
            self.current_action = "Creating new product..."
            await self._proactive_create()

        # ─── PHASE 6: BROWSER — Deep web actions ─────────────────
        if self.browser.ready and self.cycle % 4 == 0:
            self.current_action = "Browsing web for extra opportunities..."
            await self._browser_hunt()

        # ─── PHASE 7: REPORT ─────────────────────────────────────
        self.current_action = "Updating status..."
        stats = self._get_stats()

        if self.telegram.should_report():
            await self.telegram.send_daily_report(stats)
            self.telegram.mark_reported()

        # High-value opportunity alerts
        for opp in opps:
            if opp.estimated_value > 50 and opp.action_type in ("invest", "trade"):
                await self.telegram.send_opportunity_alert(opp.title, opp.source, opp.estimated_value)

        # ─── PHASE 6: LEARN — Update memory ─────────────────────────
        self.memory.update_runtime(cycles=1, hours=self.scan_interval / 3600)
        if self.cycle % 10 == 0:
            self.memory.save_learnings_report()
            log("Memory learnings saved", "🧠", "memory")

        self.current_action = "Waiting for next scan..."
        self._print_status(stats, len(opps))

    async def _execute(self, opp: Opportunity) -> bool:
        """Execute any opportunity type."""

        if opp.action_type == "apply" and opp.estimated_value > 10:
            return await self._do_proposal(opp)

        elif opp.action_type == "create_content":
            return await self._do_content(opp)

        elif opp.action_type == "trade":
            return await self._do_trade_signal(opp)

        elif opp.action_type == "invest":
            return await self._do_yield_signal(opp)

        elif opp.action_type == "analyze":
            self._log_task("analyzed", opp)
            return True

        return False

    async def _do_proposal(self, opp: Opportunity) -> bool:
        """Generate and save a freelance proposal."""
        log(f"Writing proposal: {opp.title[:45]}...", "📝", "proposal")
        proposal = await self.llm.chat(
            f"Write a 80-word winning freelance proposal for: {opp.title}. "
            f"Context: {opp.description[:120]}. Be specific, confident, mention results.",
            fast=True,
        )
        if proposal and len(proposal) > 20:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filepath = OUTPUT_DIR / f"proposal_{ts}.md"
            with open(filepath, "w") as f:
                f.write(f"# Proposal: {opp.title}\n\n")
                f.write(f"**Source:** {opp.source} | **URL:** {opp.url}\n")
                f.write(f"**Est. Value:** €{opp.estimated_value:.0f}\n\n---\n\n{proposal}\n")
            self._log_task("proposal_generated", opp, {"file": str(filepath)})
            log(f"Proposal saved → {filepath.name}", "✅", "proposal")
            return True
        return False

    async def _do_content(self, opp: Opportunity) -> bool:
        """Create monetizable content from trending topic."""
        log(f"Creating content: {opp.title[:45]}...", "📄", "content")
        content = await self.llm.chat(
            f"Write a 200-word SEO article intro about: {opp.title}. "
            f"Hook the reader, give a key insight, mention 2 tools/products as affiliate opportunities. "
            f"End with a CTA.",
            fast=True,
        )
        if content and len(content) > 30:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filepath = OUTPUT_DIR / f"article_{ts}.md"
            with open(filepath, "w") as f:
                f.write(f"# {opp.title}\n\n*Trending on {opp.source} | {opp.url}*\n\n{content}\n")

            # Save to content DB
            db = get_db()
            db.execute(
                "INSERT INTO content (user_id, content_type, title, body, platform, status) "
                "VALUES (1, 'article', ?, ?, ?, 'published')",
                (opp.title[:100], content[:5000], opp.source)
            )
            db.commit()
            db.close()

            self._log_task("content_created", opp, {"file": str(filepath)})
            log(f"Article saved → {filepath.name}", "✅", "content")

            # DISTRIBUTE — publish to real platforms with Stripe links
            self.current_action = f"Publishing: {opp.title[:30]}..."
            published = await self.distributor.distribute_article(
                opp.title[:100], content, self.stripe_links
            )
            for pub in published:
                log(f"PUBLISHED → {pub['platform']}: {pub['url']}", "🌍", "publish")
                db = get_db()
                db.execute(
                    "INSERT INTO agent_tasks (user_id, agent_type, action, input_data, output_data, status) "
                    "VALUES (1, 'distributor', 'published', ?, ?, 'live')",
                    (json.dumps({"title": opp.title[:80], "platform": pub["platform"]}),
                     json.dumps({"url": pub["url"]}))
                )
                db.commit()
                db.close()

            return True
        return False

    async def _do_trade_signal(self, opp: Opportunity) -> bool:
        """Log crypto trade signal."""
        change = opp.metadata.get("change_24h", 0)
        price = opp.metadata.get("price_usd", 0)
        log(f"SIGNAL: {opp.title} (${price:,.0f})", "📊", "crypto")
        self._log_task("trade_signal", opp, {"change": change, "price": price})
        return True

    async def _do_yield_signal(self, opp: Opportunity) -> bool:
        """Log DeFi yield opportunity."""
        apy = opp.metadata.get("apy", 0)
        tvl = opp.metadata.get("tvl", 0)
        chain = opp.metadata.get("chain", "?")
        log(f"YIELD: {apy:.1f}% APY on {chain} (TVL: ${tvl:,.0f})", "🌾", "defi")
        self._log_task("yield_found", opp, {"apy": apy, "tvl": tvl, "chain": chain})
        return True

    async def _proactive_create(self):
        """Proactively create new digital products to sell."""
        log("Proactively creating new product...", "🏭", "product")

        topics = [
            "100 AI Automation Scripts for Business",
            "The Freelancer's AI Toolkit",
            "Crypto DeFi Yield Farming Cheatsheet",
            "50 Cold Email Templates That Get Replies",
            "SEO Masterclass: Rank #1 with AI",
            "No-Code App Builder Playbook",
            "Side Hustle Starter Kit 2026",
        ]

        import random
        topic = random.choice(topics)

        content = await self.llm.chat(
            f"Create a product outline for: '{topic}'. "
            f"Include: title, 5 chapter summaries, 10 key takeaways, price recommendation. "
            f"Make it worth paying for.",
            fast=True,
        )

        if content and len(content) > 50:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filepath = OUTPUT_DIR / f"product_{ts}.md"
            with open(filepath, "w") as f:
                f.write(f"# Product Outline: {topic}\n\n{content}\n")

            db = get_db()
            db.execute(
                "INSERT INTO content (user_id, content_type, title, body, platform, status) "
                "VALUES (1, 'product', ?, ?, 'stripe', 'draft')",
                (topic, content[:5000])
            )
            db.commit()
            db.close()

            log(f"New product outline: {topic[:40]}...", "✅", "product")

    async def _browser_hunt(self):
        """Use browser to actively hunt for money-making opportunities."""
        log("Browser hunting for opportunities...", "🌐", "browser")

        skills = self.config.get("skills", ["python", "AI", "automation"])
        actions_done = 0

        # 1. Browse Upwork for jobs matching skills
        try:
            skill = random.choice(skills) if skills else "python"
            log(f"Browsing Upwork for '{skill}' jobs...", "🌐", "browser")
            jobs = await self.browser.browse_upwork_jobs(skill)
            if jobs:
                log(f"Found {len(jobs)} Upwork jobs for '{skill}'", "💼", "browser")
                for job in jobs[:3]:
                    # Generate proposal with LLM
                    if job.get("title"):
                        proposal = await self.llm.chat(
                            f"Write a 60-word winning proposal for this Upwork job: "
                            f"'{job['title']}'. Desc: {job.get('description', '')[:100]}. "
                            f"Be confident, specific, mention results.",
                            fast=True,
                        )
                        if proposal and len(proposal) > 20:
                            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                            with open(OUTPUT_DIR / f"upwork_proposal_{ts}.md", "w") as f:
                                f.write(f"# {job['title']}\n\n**Budget:** {job.get('budget', '?')}\n")
                                f.write(f"**URL:** {job.get('url', '')}\n\n---\n\n{proposal}\n")
                            log(f"Upwork proposal: {job['title'][:40]}...", "✅", "browser")
                            actions_done += 1

                            db = get_db()
                            db.execute(
                                "INSERT INTO agent_tasks (user_id, agent_type, action, input_data, output_data, status) "
                                "VALUES (1, 'browser', 'upwork_proposal', ?, ?, 'executed')",
                                (json.dumps({"title": job["title"][:80], "skill": skill}),
                                 json.dumps({"budget": job.get("budget", "?"), "url": job.get("url", "")}))
                            )
                            db.commit()
                            db.close()
            else:
                log("No Upwork jobs found (may need login)", "⬜", "browser")
        except Exception as e:
            log(f"Upwork browse error: {str(e)[:60]}", "⚠️", "browser")

        # 2. Browse Fiverr for gig ideas
        try:
            log("Browsing Fiverr for gig inspiration...", "🌐", "browser")
            gigs = await self.browser.browse_fiverr_gigs("programming-tech")
            if gigs:
                log(f"Found {len(gigs)} Fiverr gigs for inspiration", "🎯", "browser")
                for gig in gigs[:2]:
                    db = get_db()
                    db.execute(
                        "INSERT INTO agent_tasks (user_id, agent_type, action, input_data, status) "
                        "VALUES (1, 'browser', 'fiverr_research', ?, 'executed')",
                        (json.dumps({"title": gig.get("title", "")[:80], "price": gig.get("price", "")}),)
                    )
                    db.commit()
                    db.close()
                actions_done += 1
        except Exception as e:
            log(f"Fiverr browse error: {str(e)[:60]}", "⚠️", "browser")

        # 3. Research trending money topics
        try:
            interests = self.config.get("interests", ["crypto", "AI"])
            topic = random.choice(interests) if interests else "AI"
            log(f"Researching '{topic}' money opportunities...", "🌐", "browser")
            results = await self.browser.research_money_making(topic)
            if results:
                log(f"Found {len(results)} money-making resources for '{topic}'", "🔍", "browser")
                # Create content from research
                summaries = "\n".join([f"- {r.get('title', '')}: {r.get('snippet', '')[:80]}" for r in results[:5]])
                article = await self.llm.chat(
                    f"Based on this research about making money with {topic}:\n{summaries}\n\n"
                    f"Write a 200-word actionable guide. Include specific tools and steps.",
                    fast=True,
                )
                if article and len(article) > 50:
                    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                    with open(OUTPUT_DIR / f"research_{topic}_{ts}.md", "w") as f:
                        f.write(f"# How to Make Money with {topic} — Research\n\n{article}\n")
                    log(f"Research article saved for '{topic}'", "✅", "browser")
                    actions_done += 1

                    db = get_db()
                    db.execute(
                        "INSERT INTO content (user_id, content_type, title, body, platform, status) "
                        "VALUES (1, 'research', ?, ?, 'browser', 'published')",
                        (f"Money with {topic}", article[:5000])
                    )
                    db.commit()
                    db.close()
        except Exception as e:
            log(f"Research error: {str(e)[:60]}", "⚠️", "browser")

        # 4. Check live crypto prices
        try:
            log("Checking live crypto prices...", "🌐", "browser")
            crypto = await self.browser.check_crypto_prices()
            prices = crypto.get("prices", [])
            if prices:
                for p in prices[:5]:
                    change = p.get("change_24h", "0%")
                    log(f"{p.get('name', '?')}: {p.get('price', '?')} ({change})", "📊", "browser_crypto")
                actions_done += 1
        except Exception as e:
            log(f"Crypto price check error: {str(e)[:60]}", "⚠️", "browser")

        log(f"Browser hunt complete: {actions_done} actions", "🌐", "browser")

        # Take final screenshot
        try:
            await self.browser.screenshot("hunt_complete")
        except Exception:
            pass

    def _log_task(self, action: str, opp: Opportunity, extra: dict = None):
        """Log executed action to database."""
        db = get_db()
        output = {
            "url": opp.url,
            "value": opp.estimated_value,
            "source": opp.source,
        }
        if extra:
            output.update(extra)
        db.execute(
            "INSERT INTO agent_tasks (user_id, agent_type, action, input_data, output_data, status) "
            "VALUES (1, 'autonomous', ?, ?, ?, 'executed')",
            (action, json.dumps({"title": opp.title[:100], "source": opp.source}),
             json.dumps(output))
        )
        db.commit()
        db.close()

    def _get_stats(self) -> dict:
        db = get_db()
        try:
            r = lambda q: db.execute(q).fetchone()["v"]
            stats = {
                "revenue": r("SELECT COALESCE(SUM(amount), 0) as v FROM transactions"),
                "content_count": r("SELECT COUNT(*) as v FROM content"),
                "proposals": r("SELECT COUNT(*) as v FROM agent_tasks WHERE action = 'proposal_generated'"),
                "articles": r("SELECT COUNT(*) as v FROM agent_tasks WHERE action = 'content_created'"),
                "trade_signals": r("SELECT COUNT(*) as v FROM agent_tasks WHERE action = 'trade_signal'"),
                "yield_signals": r("SELECT COUNT(*) as v FROM agent_tasks WHERE action = 'yield_found'"),
                "products": r("SELECT COUNT(*) as v FROM agent_tasks WHERE action = 'product_created'"),
                "total_actions": r("SELECT COUNT(*) as v FROM agent_tasks WHERE agent_type = 'autonomous'"),
                "cycles": self.cycle,
            }
        except Exception:
            stats = {"revenue": 0, "content_count": 0, "proposals": 0, "articles": 0,
                     "trade_signals": 0, "yield_signals": 0, "products": 0, "total_actions": 0, "cycles": self.cycle}
        db.close()
        return stats

    def _print_status(self, stats: dict, opps_count: int):
        uptime = int(time.time() - self.start_time)
        h, m = uptime // 3600, (uptime % 3600) // 60
        fallback = " (→ Ollama fallback)" if self.llm.claude_failures >= 3 else ""

        print(f"""
┌──────────────────────────────────────────────────────────┐
│  📊 MONEYBOT — Cycle #{self.cycle:<6} Uptime: {h}h{m:02d}m
│──────────────────────────────────────────────────────────│
│  🔍 Opportunities scanned: {opps_count:>10}
│  📝 Proposals generated:   {stats['proposals']:>10}
│  📄 Articles created:      {stats['articles']:>10}
│  📊 Crypto signals:        {stats['trade_signals']:>10}
│  🌾 DeFi yields found:     {stats['yield_signals']:>10}
│  🏭 Products created:      {stats['products']:>10}
│  ⚡ Total actions:          {stats['total_actions']:>10}
│  💰 Revenue:               €{stats['revenue']:>9.2f}
│  💎 Wallet: {self.wallet.address[:8]}...{self.wallet.address[-4:]}
│  🧠 LLM: {self.config.get('llm_provider', '?')}{fallback}
└──────────────────────────────────────────────────────────┘""", flush=True)

    async def shutdown(self):
        self.running = False
        stats = self._get_stats()
        await self.telegram.send_status(
            f"MoneyBot stopped.\nCycles: {self.cycle}\n"
            f"Proposals: {stats['proposals']}\nContent: {stats['content_count']}"
        )
        await self.browser.close()
        await self.distributor.close()
        await self.scanner.close()
        await self.llm.close()
        await self.telegram.close()


async def main():
    banner()
    init_db()

    # Ensure user
    db = get_db()
    if not db.execute("SELECT id FROM users WHERE id = 1").fetchone():
        db.execute("INSERT INTO users (id, username, strategy) VALUES (1, 'moneybot_user', 'autonomous')")
        db.commit()
    db.close()

    # Load config or setup
    if not CONFIG_FILE.exists():
        print("  First run! Starting setup wizard...\n", flush=True)
        config = run_setup()
    else:
        config = load_config()
        log("Config loaded", "✅", "startup")

    # Create and run daemon
    bot = MoneyBotDaemon(config)

    # Handle graceful shutdown
    def signal_handler(sig, frame):
        print("\n  🛑 Shutting down...", flush=True)
        bot.running = False

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        await bot.run_forever()
    except KeyboardInterrupt:
        pass

    await bot.shutdown()
    stats = bot._get_stats()
    print(f"\n  📋 Final: {stats['total_actions']} actions, {stats['proposals']} proposals, "
          f"{stats['articles']} articles, €{stats['revenue']:.2f} revenue", flush=True)
    print(f"  💎 Wallet: {bot.wallet.address}", flush=True)
    print(f"  📁 Output: {OUTPUT_DIR}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
