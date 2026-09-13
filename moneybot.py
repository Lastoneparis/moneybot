#!/usr/bin/env python3
"""MoneyBot — THE autonomous money-making agent.

Runs 24/7 like a human freelancer at their laptop:
1. Scans for jobs (Reddit, HN, Upwork, Remotive)
2. Applies with personalized pitches
3. Monitors DMs & inbox — replies to interested clients
4. Negotiates terms
5. Does the actual work with Claude Code
6. Delivers and follows up
7. Publishes content with Stripe links
8. Monitors crypto/DeFi opportunities
9. Learns and improves over time

One script. Full autonomy. Never sleeps.
"""

import asyncio
import os
import sys
import signal
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from dotenv import load_dotenv
load_dotenv()

from config.database import init_db, get_db
from agents.smart_freelancer import SmartFreelancer
from agents.opportunity_scanner import OpportunityScanner
from agents.llm_engine import LLMEngine
from agents.distributor import DistributorAgent
from agents.memory import BotMemory
from tools.telegram_reporter import TelegramReporter
from tools.crypto_wallet import CryptoWallet
from setup import load_config, CONFIG_FILE

OUTPUT = Path(__file__).parent / "output"


def log(msg, icon="", cat="system"):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"  [{ts}] {icon} {msg}", flush=True)
    try:
        db = get_db()
        db.execute(
            "INSERT INTO agent_tasks (user_id, agent_type, action, input_data, status) "
            "VALUES (1, 'log', ?, ?, 'info')",
            (cat, f'{{"message": "{icon} {msg[:100]}"}}')
        )
        db.commit()
        db.close()
    except:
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
║   THE AUTONOMOUS FREELANCER — v4.0                           ║
║   "I find work. I do work. I get paid. I never sleep."       ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
""", flush=True)


async def main():
    banner()
    init_db()

    # Ensure user exists
    db = get_db()
    if not db.execute("SELECT id FROM users WHERE id = 1").fetchone():
        db.execute("INSERT INTO users (id, username, strategy) VALUES (1, 'moneybot', 'autonomous_freelancer')")
        db.commit()
    db.close()

    config = load_config() if CONFIG_FILE.exists() else {}
    log("Config loaded", "✅")

    # Init all systems
    llm = LLMEngine(config)
    scanner = OpportunityScanner()
    distributor = DistributorAgent()
    wallet = CryptoWallet()
    memory = BotMemory()
    telegram = TelegramReporter(
        bot_token=config.get("telegram_bot_token", ""),
        chat_id=config.get("telegram_chat_id", ""),
    )

    # Smart freelancer (the star — self-questioning, adaptive)
    freelancer = SmartFreelancer()
    await freelancer.start_browser()
    log("Smart freelancer: ONLINE (self-questioning mode)", "💼")

    # LLM check
    providers = await llm.check_providers()
    for name, avail in providers.items():
        if name != "ollama_models" and isinstance(avail, bool) and avail:
            log(f"{name}: ready", "✅")

    log(f"Wallet: {wallet.get_address()[:10]}...", "💎")
    log("Dashboard: http://localhost:8501", "🖥️")

    start_time = time.time()
    cycle = 0
    running = True

    def stop(sig, frame):
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)

    log("LIVE — I find work, I do work, I get paid, I never sleep.", "🚀")

    while running:
        cycle += 1
        uptime = int(time.time() - start_time)
        h, m = uptime // 3600, (uptime % 3600) // 60

        print(f"\n{'='*58}", flush=True)
        print(f"  🔄 CYCLE #{cycle} — {datetime.now().strftime('%H:%M:%S')} (uptime: {h}h{m:02d}m)", flush=True)
        print(f"{'='*58}", flush=True)

        try:
            # ─── REDDIT FREELANCE (every cycle) ───────────────────
            log("Reddit freelancer working...", "💼", "reddit")
            await freelancer.full_cycle()

            # ─── OPPORTUNITY SCAN (every cycle) ───────────────────
            log("Scanning web opportunities...", "🔍", "scan")
            opps = await scanner.scan_all()
            log(f"Found {len(opps)} opportunities", "📋", "scan")

            # ─── CONTENT + DISTRIBUTION (every 3rd cycle) ─────────
            if cycle % 3 == 1:
                for opp in sorted(opps, key=lambda x: x.estimated_value, reverse=True)[:2]:
                    if opp.action_type == "create_content":
                        import subprocess
                        content = subprocess.run(
                            ["/Users/HUGOMORICEAU/.local/bin/claude", "-p",
                             f"Write a 150-word SEO article intro about: {opp.title}. "
                             f"Include hook, insight, mention 2 tools. End with CTA.",
                             "--output-format", "text", "--model", "haiku"],
                            capture_output=True, text=True, timeout=60
                        ).stdout.strip()

                        if content and len(content) > 50:
                            # Publish with Stripe links
                            links = []
                            links_file = OUTPUT / "payment_links.txt"
                            if links_file.exists():
                                for line in links_file.read_text().strip().split("\n"):
                                    parts = line.split("|")
                                    if len(parts) >= 3:
                                        links.append({"name": parts[0].strip(), "price": parts[1].strip(), "url": parts[2].strip()})

                            pubs = await distributor.distribute_article(opp.title[:100], content, links)
                            for p in pubs:
                                log(f"PUBLISHED → {p['platform']}: {p['url']}", "🌍", "publish")

            # ─── CRYPTO/DEFI (log signals) ────────────────────────
            for opp in opps:
                if opp.action_type == "invest" and opp.metadata.get("apy", 0) > 50:
                    log(f"DeFi: {opp.title} ({opp.metadata['apy']:.0f}% APY)", "🌾", "defi")

            # ─── MEMORY ──────────────────────────────────────────
            memory.update_runtime(cycles=1)
            if cycle % 10 == 0:
                memory.save_learnings_report()

        except Exception as e:
            log(f"Cycle error: {str(e)[:80]}", "⚠️", "error")

        # ─── STATUS ──────────────────────────────────────────────
        db = get_db()
        stats = {
            "applied": len(freelancer.strategy.get("jobs_applied", [])),
            "dms_answered": freelancer.strategy.get("dms_replied", 0),
            "jobs": len(freelancer.strategy.get("jobs_won", [])),
            "content": (db.execute("SELECT COUNT(*) as v FROM content").fetchone() or {"v": 0})["v"],
            "actions": (db.execute("SELECT COUNT(*) as v FROM agent_tasks WHERE agent_type != 'log'").fetchone() or {"v": 0})["v"],
        }
        db.close()

        print(f"""
┌──────────────────────────────────────────────────────────┐
│  📊 MONEYBOT FREELANCER — Cycle #{cycle:<5} Uptime: {h}h{m:02d}m
│──────────────────────────────────────────────────────────│
│  💼 Jobs applied:          {stats['applied']:>10}
│  📩 DMs answered:          {stats['dms_answered']:>10}
│  🏗️  Jobs in progress:      {stats['jobs']:>10}
│  📄 Content published:     {stats['content']:>10}
│  ⚡ Total actions:          {stats['actions']:>10}
│  🧠 LLM: {config.get('llm_provider', 'claude_code')}
└──────────────────────────────────────────────────────────┘""", flush=True)

        # Wait before next cycle (check DMs more often than scanning)
        wait = 90  # 90 seconds between cycles
        log(f"Next cycle in {wait}s...", "⏳")
        await asyncio.sleep(wait)

    # Shutdown
    log("Shutting down...", "🛑")
    await freelancer.close()
    await scanner.close()
    await distributor.close()
    await llm.close()
    log(f"Stopped after {cycle} cycles. Applied to {len(freelancer.applied_urls)} jobs.", "📋")


if __name__ == "__main__":
    asyncio.run(main())
