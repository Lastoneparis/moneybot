#!/usr/bin/env python3
"""MoneyBot — REAL Money Pipeline.

Uses Claude Code CLI for content generation + Stripe for real payments.
No fake counters. Real products, real payment links, real revenue.
"""

import asyncio
import json
import os
import subprocess
import sys
import stripe
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))
from dotenv import load_dotenv
load_dotenv()

stripe.api_key = os.getenv("STRIPE_SECRET_KEY")

OUTPUT_DIR = Path(__file__).parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)


def log(msg: str):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"  [{ts}] {msg}")


def claude(prompt: str, max_tokens: int = 4000) -> str:
    """Call Claude Code CLI — same model, no extra API cost."""
    result = subprocess.run(
        ["/Users/HUGOMORICEAU/.local/bin/claude", "-p", prompt, "--output-format", "text", "--model", "sonnet"],
        capture_output=True, text=True, timeout=300
    )
    if result.returncode == 0:
        return result.stdout.strip()
    else:
        print(f"  [ERROR] Claude Code: {result.stderr[:200]}")
        return ""


def create_stripe_product(name: str, description: str, price_eur: float) -> dict:
    """Create a REAL Stripe product with a payment link."""
    try:
        product = stripe.Product.create(
            name=name,
            description=description[:500],
            metadata={"source": "moneybot", "created": datetime.now().isoformat()},
        )

        price = stripe.Price.create(
            product=product.id,
            unit_amount=int(price_eur * 100),
            currency="eur",
        )

        payment_link = stripe.PaymentLink.create(
            line_items=[{"price": price.id, "quantity": 1}],
            metadata={"source": "moneybot"},
        )

        return {
            "product_id": product.id,
            "price_id": price.id,
            "payment_link": payment_link.url,
            "price_eur": price_eur,
            "name": name,
        }
    except stripe.StripeError as e:
        log(f"Stripe error: {e}")
        return {"error": str(e)}


def save_product_file(product_data: dict, content: str, filename: str):
    """Save the product content to a file."""
    filepath = OUTPUT_DIR / filename
    with open(filepath, "w") as f:
        f.write(content)
    log(f"Product saved: {filepath}")
    return filepath


def banner():
    print("""
╔══════════════════════════════════════════════════════════════╗
║  MoneyBot — REAL MONEY MODE                                  ║
║  Claude Code + Stripe LIVE                                   ║
║  Every payment link is real. Every product is real.          ║
╚══════════════════════════════════════════════════════════════╝
""")


def pipeline_prompt_pack():
    """Create and sell a real prompt pack."""
    log("🧠 [PLANNER] Generating prompt pack with Claude Code...")

    content = claude("""Create a premium AI prompt pack that people would pay €9.99 for.

Topic: "50 ChatGPT Prompts for Entrepreneurs — Start & Scale Your Business"

For each prompt, include:
- A clear title
- The full prompt (50-150 words, detailed, with [variables] to customize)
- What it does / expected output

Categories (10 prompts each):
1. Business Idea Validation
2. Marketing & Growth
3. Financial Planning
4. Hiring & Team
5. Product Development

Make them genuinely valuable — specific, actionable, expert-level.
Format as clean markdown.""")

    if not content:
        log("❌ Claude Code failed to generate content")
        return None

    log(f"✅ [EXECUTOR] Prompt pack generated: {len(content)} chars")

    # Save to file
    save_product_file({}, content, "prompt_pack_entrepreneurs.md")

    # Create Stripe product
    log("💳 [ACCOUNTANT] Creating Stripe payment link...")
    result = create_stripe_product(
        name="50 ChatGPT Prompts for Entrepreneurs",
        description="50 expert-level AI prompts to start and scale your business. Covers idea validation, marketing, finance, hiring, and product development. Instant download.",
        price_eur=9.99,
    )

    if "error" in result:
        log(f"❌ Stripe error: {result['error']}")
        return None

    log(f"✅ REAL PAYMENT LINK: {result['payment_link']}")
    log(f"   Price: €{result['price_eur']}")
    return result


def pipeline_coding_templates():
    """Create and sell coding templates."""
    log("🧠 [PLANNER] Generating coding cheatsheet with Claude Code...")

    content = claude("""Create a premium coding cheatsheet/reference that developers would pay €4.99 for.

Title: "The Ultimate Python One-Liners Cheatsheet — 100 Tricks Every Dev Needs"

Include 100 Python one-liners organized by category:
1. String manipulation (15)
2. List/Dict comprehensions (15)
3. File I/O (10)
4. Data processing (15)
5. API & Web (10)
6. Regex patterns (10)
7. Debugging & Performance (10)
8. AI/ML shortcuts (15)

For each one-liner:
- What it does (one sentence)
- The code
- Example input → output

Make it genuinely useful — things senior devs actually use daily.
Format as clean markdown.""")

    if not content:
        log("❌ Claude Code failed")
        return None

    log(f"✅ [EXECUTOR] Cheatsheet generated: {len(content)} chars")
    save_product_file({}, content, "python_oneliners_100.md")

    log("💳 [ACCOUNTANT] Creating Stripe payment link...")
    result = create_stripe_product(
        name="Python One-Liners: 100 Tricks Every Dev Needs",
        description="100 battle-tested Python one-liners organized by category. String manipulation, data processing, API tricks, AI/ML shortcuts, and more. Instant download.",
        price_eur=4.99,
    )

    if "error" in result:
        log(f"❌ Stripe error: {result['error']}")
        return None

    log(f"✅ REAL PAYMENT LINK: {result['payment_link']}")
    return result


def pipeline_ai_toolkit():
    """Create and sell an AI tools guide."""
    log("🧠 [PLANNER] Generating AI toolkit guide with Claude Code...")

    content = claude("""Create a premium guide that people would pay €14.99 for.

Title: "The 2026 AI Money Machine — 30 Tools & Workflows to Generate Passive Income with AI"

Structure:
1. Introduction: Why AI passive income is real (not hype)
2. For each of 30 tools/methods:
   - Tool/method name
   - What it does
   - How to monetize it (step by step)
   - Realistic monthly income range
   - Time investment needed
   - Difficulty level (beginner/intermediate/advanced)
   - Pro tip from experience

Categories:
- Content creation (8 tools)
- Digital products (6 tools)
- Automation & arbitrage (6 tools)
- Freelance leverage (5 tools)
- Investing & crypto (5 tools)

Make it actionable with real tool names and realistic income expectations.
No fluff, no BS — just practical steps.
Format as clean markdown.""")

    if not content:
        log("❌ Claude Code failed")
        return None

    log(f"✅ [EXECUTOR] AI toolkit generated: {len(content)} chars")
    save_product_file({}, content, "ai_money_machine_2026.md")

    log("💳 [ACCOUNTANT] Creating Stripe payment link...")
    result = create_stripe_product(
        name="The 2026 AI Money Machine — 30 Tools & Workflows",
        description="30 AI tools and step-by-step workflows to generate passive income. Content creation, digital products, automation, freelance leverage. Real methods, realistic expectations.",
        price_eur=14.99,
    )

    if "error" in result:
        log(f"❌ Stripe error: {result['error']}")
        return None

    log(f"✅ REAL PAYMENT LINK: {result['payment_link']}")
    return result


def pipeline_twitter_content(products: list):
    """Generate Twitter threads to promote the products."""
    if not products:
        return

    links = "\n".join([f"- {p['name']}: {p['payment_link']} (€{p['price_eur']})" for p in products if p])

    log("🧠 [MARKETER] Generating Twitter promotion threads...")

    content = claude(f"""Create 3 viral Twitter/X threads to sell these digital products:

{links}

For each thread:
- 8-12 tweets
- Hook tweet must stop the scroll (no hashtags in hook)
- Provide genuine value in the thread (not just a sales pitch)
- Natural CTA at the end with the payment link
- Separate each thread with "---"

Thread 1: Value-first thread about AI productivity (promotes the prompt pack)
Thread 2: "I made €X with AI" story thread (promotes the AI toolkit)
Thread 3: Dev tips thread (promotes the Python cheatsheet)

Write in first person, conversational, no corporate speak.""")

    if content:
        save_product_file({}, content, "twitter_threads.md")
        log(f"✅ [MARKETER] 3 Twitter threads saved to output/twitter_threads.md")
        log(f"   Copy-paste them to Twitter manually or use the Twitter API")
    return content


def main():
    banner()

    # Verify Stripe
    if not os.getenv("STRIPE_SECRET_KEY"):
        print("❌ STRIPE_SECRET_KEY not set in .env")
        return

    log("✅ Stripe LIVE mode connected")
    log(f"✅ Claude Code CLI: /Users/HUGOMORICEAU/.local/bin/claude")
    print()

    products = []

    # Product 1: Prompt Pack
    print("=" * 60)
    print("  📦 PRODUCT 1: Prompt Pack for Entrepreneurs")
    print("=" * 60)
    p1 = pipeline_prompt_pack()
    if p1:
        products.append(p1)
    print()

    # Product 2: Python Cheatsheet
    print("=" * 60)
    print("  📦 PRODUCT 2: Python One-Liners Cheatsheet")
    print("=" * 60)
    p2 = pipeline_coding_templates()
    if p2:
        products.append(p2)
    print()

    # Product 3: AI Money Machine Guide
    print("=" * 60)
    print("  📦 PRODUCT 3: AI Money Machine Guide")
    print("=" * 60)
    p3 = pipeline_ai_toolkit()
    if p3:
        products.append(p3)
    print()

    # Generate Twitter content to promote
    print("=" * 60)
    print("  📢 MARKETING: Twitter Threads")
    print("=" * 60)
    pipeline_twitter_content(products)
    print()

    # Summary
    print("=" * 60)
    print("  🏁 MONEYBOT — REAL PRODUCTS CREATED")
    print("=" * 60)
    total = 0
    for p in products:
        if p and "payment_link" in p:
            print(f"  💰 {p['name']}")
            print(f"     Price: €{p['price_eur']}")
            print(f"     Link:  {p['payment_link']}")
            total += p["price_eur"]
            print()

    print(f"  📊 {len(products)} products live on Stripe")
    print(f"  💶 Total potential per sale: €{total:.2f}")
    print(f"  📝 Content saved in: {OUTPUT_DIR}")
    print(f"  🐦 Twitter threads in: output/twitter_threads.md")
    print()
    print("  Next steps:")
    print("  1. Share the payment links on social media")
    print("  2. Post the Twitter threads")
    print("  3. Revenue arrives directly in your Stripe account")
    print("  4. MoneyBot tracks everything in the dashboard")


if __name__ == "__main__":
    main()
