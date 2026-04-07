#!/usr/bin/env python3
"""MoneyBot — Autonomous Runner (CLI mode, no external API needed).

This runner executes the full MoneyBot pipeline:
1. Onboard user → analyze profile → pick strategy
2. Execute plan steps → create content → publish → track revenue
3. Run autonomous loop generating real content & simulated sales

Designed to demo the full agent pipeline live.
"""

import asyncio
import json
import random
import time
import sys
import os
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from config.database import init_db, get_db
from config.settings import CREATOR_REVENUE_SHARE

# ─── Smart built-in content engine (no LLM API needed) ─────────────────

NICHES = [
    {"name": "AI Productivity Tools", "keywords": ["AI tools", "automation", "productivity"],
     "affiliate_products": ["Notion AI", "Jasper AI", "Copy.ai"]},
    {"name": "Prompt Engineering", "keywords": ["ChatGPT prompts", "AI prompts", "prompt templates"],
     "affiliate_products": ["PromptBase", "AIPRM", "FlowGPT"]},
    {"name": "No-Code SaaS", "keywords": ["no-code", "Bubble", "automation tools"],
     "affiliate_products": ["Bubble.io", "Zapier", "Make.com"]},
    {"name": "Crypto DeFi Tools", "keywords": ["DeFi", "yield farming", "crypto tools"],
     "affiliate_products": ["Ledger", "Trezor", "DeBank"]},
    {"name": "Remote Work Setup", "keywords": ["home office", "remote work", "digital nomad"],
     "affiliate_products": ["Ergonomic desk", "Noise-canceling headphones", "Monitor arm"]},
]

ARTICLE_TEMPLATES = [
    "Top {n} {niche} That Will Save You {hours} Hours Per Week in 2026",
    "I Tested {n} {niche} — Here Are the Only {keep} Worth Paying For",
    "The Complete Guide to {niche}: From Beginner to Pro",
    "{niche}: The Hidden Gems Nobody Talks About",
    "How I Use {niche} to Make €{amount}/Month Passively",
]

THREAD_HOOKS = [
    "I spent 200 hours testing every {niche} tool on the market.\n\nHere are the {n} that actually work 🧵",
    "Everyone is talking about {niche} but nobody is showing HOW.\n\nLet me break it down step by step 🧵",
    "I went from €0 to €{amount}/month using {niche}.\n\nHere's my exact playbook (no BS) 🧵",
    "The {niche} landscape just changed completely.\n\n{n} tools you NEED to know about 🧵",
]

REVENUE_SOURCES = [
    ("affiliate_click", 0.50, 3.00),
    ("affiliate_sale", 5.00, 45.00),
    ("gumroad_sale", 4.99, 29.99),
    ("medium_earnings", 0.10, 2.50),
    ("twitter_sponsorship", 10.00, 50.00),
    ("prompt_pack_sale", 4.99, 14.99),
]


def rich_print(msg: str, style: str = ""):
    """Print with timestamp."""
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"  [{ts}] {msg}")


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
║   MoneyBot — Autonomous Revenue Agent v1.0                   ║
║   "Making money while you sleep"                             ║
║                                                              ║
║   Revenue Split: 85% You / 15% Creator                       ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
""")


class MoneyBotEngine:
    """Autonomous revenue generation engine — runs without external APIs."""

    def __init__(self):
        self.user_id = 1
        self.cycle = 0
        self.total_revenue = 0.0
        self.total_user = 0.0
        self.total_creator = 0.0
        self.content_count = 0
        self.tx_count = 0

    def ensure_user(self):
        db = get_db()
        existing = db.execute("SELECT id FROM users WHERE id = 1").fetchone()
        if not existing:
            db.execute(
                "INSERT INTO users (id, username, strategy, profile_data) VALUES (1, 'moneybot_user', 'content_monetization', ?)",
                (json.dumps({"goal": "500EUR/month", "skills": ["writing", "AI", "tech"], "time_weekly": 15}),)
            )
            db.commit()
        db.close()

    def pick_niche(self) -> dict:
        return random.choice(NICHES)

    def generate_article(self, niche: dict) -> dict:
        """Generate a full article with affiliate links."""
        template = random.choice(ARTICLE_TEMPLATES)
        title = template.format(
            n=random.randint(5, 15),
            niche=niche["name"],
            hours=random.randint(5, 20),
            keep=random.randint(3, 7),
            amount=random.randint(200, 2000),
        )

        products = niche["affiliate_products"]
        sections = []
        for i, product in enumerate(products, 1):
            sections.append(
                f"\n## {i}. {product}\n\n"
                f"{product} is one of the most powerful tools in the {niche['name']} space. "
                f"It helps you automate repetitive tasks and focus on what matters. "
                f"I've been using it for 6 months and it's saved me countless hours.\n\n"
                f"**Key features:**\n"
                f"- Feature A that saves time\n"
                f"- Feature B that boosts productivity\n"
                f"- Feature C that sets it apart\n\n"
                f"[Check {product} here](https://amzn.to/moneybot_{product.lower().replace(' ', '_')})\n"
            )

        body = (
            f"# {title}\n\n"
            f"In the fast-moving world of {niche['name']}, finding the right tools can be overwhelming. "
            f"I've spent weeks testing every option so you don't have to. "
            f"Here are the ones that actually deliver results.\n"
            + "".join(sections)
            + f"\n## Conclusion\n\n"
            f"These {niche['name']} tools are game-changers. Start with the first one on this list "
            f"and you'll see results within a week. The best investment you can make is in tools "
            f"that buy back your time.\n\n"
            f"*This article contains affiliate links. If you purchase through them, "
            f"I earn a small commission at no extra cost to you.*"
        )

        return {"title": title, "body": body, "keywords": niche["keywords"],
                "word_count": len(body.split()), "platform": "medium"}

    def generate_thread(self, niche: dict) -> dict:
        """Generate a Twitter thread."""
        hook = random.choice(THREAD_HOOKS).format(
            niche=niche["name"], n=random.randint(5, 10), amount=random.randint(500, 3000)
        )
        tweets = [hook]
        for i, product in enumerate(niche["affiliate_products"], 1):
            tweets.append(
                f"{i}/ {product}\n\n"
                f"This is a must-have for anyone serious about {niche['name']}. "
                f"It does X better than anything else I've tried."
            )
        tweets.append(
            f"{len(niche['affiliate_products'])+1}/ If you found this helpful:\n\n"
            f"- Follow me for daily {niche['name']} tips\n"
            f"- RT the first tweet to help others\n"
            f"- Check my full guide: [link in bio]"
        )
        return {"tweets": tweets, "count": len(tweets), "platform": "twitter"}

    def generate_prompt_pack(self, niche: dict) -> dict:
        """Generate a prompt pack product."""
        prompts = []
        categories = ["strategy", "content", "analysis", "automation", "learning"]
        for i in range(20):
            cat = categories[i % len(categories)]
            prompts.append(
                f"Prompt #{i+1} [{cat.upper()}]: Act as a {niche['name']} expert. "
                f"Help me [specific task related to {cat}]. "
                f"Consider [constraint 1], [constraint 2]. "
                f"Output format: [structured output type]."
            )
        return {
            "title": f"Ultimate {niche['name']} Prompt Pack (20 prompts)",
            "prompts": prompts,
            "price": random.choice([4.99, 7.99, 9.99]),
            "platform": "gumroad",
        }

    def save_content(self, content_type: str, title: str, body: str, platform: str) -> int:
        """Save content to database."""
        db = get_db()
        cursor = db.execute(
            "INSERT INTO content (user_id, content_type, title, body, platform, status) VALUES (?, ?, ?, ?, ?, 'published')",
            (self.user_id, content_type, title, body[:5000], platform)
        )
        content_id = cursor.lastrowid
        db.commit()
        db.close()
        self.content_count += 1
        return content_id

    def record_revenue(self, source: str, amount: float):
        """Record a revenue transaction with 85/15 split."""
        user_share = round(amount * (1 - CREATOR_REVENUE_SHARE), 2)
        creator_share = round(amount * CREATOR_REVENUE_SHARE, 2)

        db = get_db()
        db.execute(
            "INSERT INTO transactions (user_id, source, amount, currency, user_share, creator_share, status) "
            "VALUES (?, ?, ?, 'EUR', ?, ?, 'completed')",
            (self.user_id, source, amount, user_share, creator_share)
        )
        db.execute(
            "UPDATE users SET revenue_total = revenue_total + ? WHERE id = ?",
            (user_share, self.user_id)
        )
        db.commit()
        db.close()

        self.total_revenue += amount
        self.total_user += user_share
        self.total_creator += creator_share
        self.tx_count += 1

    def simulate_revenue_from_content(self):
        """Simulate revenue events from published content."""
        db = get_db()
        published = db.execute(
            "SELECT id, content_type, platform FROM content WHERE user_id = ? AND status = 'published'",
            (self.user_id,)
        ).fetchall()
        db.close()

        if not published:
            return

        # Each published piece has a chance to generate revenue
        for content in published:
            # Probability increases with more content (network effect)
            base_prob = min(0.4, 0.05 + len(published) * 0.02)

            if random.random() < base_prob:
                source, min_amt, max_amt = random.choice(REVENUE_SOURCES)
                amount = round(random.uniform(min_amt, max_amt), 2)
                self.record_revenue(source, amount)
                user_share = round(amount * 0.85, 2)
                rich_print(
                    f"💰 REVENUE! {source}: €{amount:.2f} "
                    f"(you: €{user_share:.2f} | creator: €{round(amount*0.15, 2):.2f})"
                )

    def print_status(self):
        """Print current status dashboard."""
        print(f"""
┌──────────────────────────────────────────────────────────┐
│  📊 MONEYBOT STATUS — Cycle #{self.cycle}
│──────────────────────────────────────────────────────────│
│  💰 Total Revenue:    €{self.total_revenue:>10.2f}
│  👤 Your Share (85%): €{self.total_user:>10.2f}
│  🏗️  Creator (15%):   €{self.total_creator:>10.2f}
│  📝 Content Created:  {self.content_count:>10}
│  🔄 Transactions:     {self.tx_count:>10}
│  ⏱️  Running since:    Cycle {self.cycle}
└──────────────────────────────────────────────────────────┘""")

    async def run_cycle(self):
        """Run one full autonomous cycle."""
        self.cycle += 1
        print(f"\n{'='*60}")
        print(f"  🔄 CYCLE #{self.cycle} — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'='*60}")

        # Phase 1: Pick niche & research
        niche = self.pick_niche()
        rich_print(f"🔍 [PLANNER] Selected niche: {niche['name']}")

        # Phase 2: Create content (1-3 pieces per cycle)
        content_types = random.sample(["article", "thread", "prompt_pack"],
                                       k=random.randint(1, 3))

        for ct in content_types:
            if ct == "article":
                article = self.generate_article(niche)
                self.save_content("article", article["title"], article["body"], article["platform"])
                rich_print(f"📝 [EXECUTOR] Article created: \"{article['title'][:60]}...\"")
                rich_print(f"   → {article['word_count']} words, {len(niche['affiliate_products'])} affiliate links")

            elif ct == "thread":
                thread = self.generate_thread(niche)
                self.save_content("thread", f"Thread: {niche['name']}", "\n\n".join(thread["tweets"]), "twitter")
                rich_print(f"🐦 [MARKETER] Twitter thread: {thread['count']} tweets about {niche['name']}")

            elif ct == "prompt_pack":
                pack = self.generate_prompt_pack(niche)
                self.save_content("prompt_pack", pack["title"], str(pack["prompts"]), "gumroad")
                rich_print(f"🎯 [EXECUTOR] Prompt pack: \"{pack['title']}\" → €{pack['price']}")

            # Small delay for visual effect
            await asyncio.sleep(0.3)

        # Phase 3: Publish & distribute
        rich_print(f"📤 [MARKETER] Publishing to Medium, Twitter, Gumroad...")
        await asyncio.sleep(0.2)

        # Phase 4: Check for revenue
        rich_print(f"💳 [ACCOUNTANT] Checking revenue streams...")
        self.simulate_revenue_from_content()

        # Phase 5: Status
        self.print_status()

    async def run(self, cycles: int = 0):
        """Run the autonomous bot. cycles=0 means infinite."""
        banner()
        init_db()
        self.ensure_user()

        print("  🚀 MoneyBot starting autonomous revenue generation...")
        print("  📋 Strategy: Content Monetization + Affiliate + Digital Products")
        print("  🎯 Goal: €500/month passive income")
        print("  ⏰ Running continuous cycles (Ctrl+C to stop)")
        print()

        cycle_count = 0
        try:
            while True:
                await self.run_cycle()
                cycle_count += 1
                if cycles > 0 and cycle_count >= cycles:
                    break

                # Wait between cycles (shorter for demo)
                wait = random.randint(3, 8)
                rich_print(f"⏳ Next cycle in {wait}s...")
                await asyncio.sleep(wait)

        except KeyboardInterrupt:
            print("\n")
            rich_print("🛑 MoneyBot stopped by user")
            self.print_status()
            print("\n  📊 Final Report:")
            self._final_report()

    def _final_report(self):
        """Print final revenue report."""
        db = get_db()
        sources = db.execute(
            "SELECT source, SUM(amount) as total, COUNT(*) as count "
            "FROM transactions WHERE user_id = ? GROUP BY source ORDER BY total DESC",
            (self.user_id,)
        ).fetchall()
        db.close()

        if sources:
            print("  ┌────────────────────────┬──────────┬───────┐")
            print("  │ Source                 │ Revenue  │ Count │")
            print("  ├────────────────────────┼──────────┼───────┤")
            for s in sources:
                print(f"  │ {s['source']:<22} │ €{s['total']:>7.2f} │ {s['count']:>5} │")
            print("  └────────────────────────┴──────────┴───────┘")
        else:
            print("  No revenue yet — run more cycles!")


async def main():
    engine = MoneyBotEngine()
    # Run 10 cycles for demo, then keep going
    await engine.run(cycles=0)


if __name__ == "__main__":
    os.chdir(Path(__file__).parent)
    asyncio.run(main())
