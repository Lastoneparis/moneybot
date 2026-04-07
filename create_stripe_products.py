#!/usr/bin/env python3
"""Create REAL Stripe products with payment links."""

import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from dotenv import load_dotenv
load_dotenv()

import stripe
stripe.api_key = os.getenv("STRIPE_SECRET_KEY")

PRODUCTS = [
    {
        "name": "50 ChatGPT Prompts for Entrepreneurs",
        "description": "50 expert-level AI prompts to start and scale your business. Covers idea validation, marketing, finance, hiring, and product development. Instant download as Markdown/PDF.",
        "price_eur": 9.99,
        "file": "prompt_pack_entrepreneurs.md",
    },
    {
        "name": "Python One-Liners: 100 Tricks Every Dev Needs",
        "description": "100 battle-tested Python one-liners organized by category. String manipulation, data processing, API tricks, AI/ML shortcuts. Instant download.",
        "price_eur": 4.99,
        "file": "python_oneliners_100.md",
    },
    {
        "name": "The 2026 AI Money Machine — 30 Tools & Workflows",
        "description": "30 AI tools and step-by-step workflows to generate passive income. Content creation, digital products, automation, freelance leverage. Actionable guide.",
        "price_eur": 14.99,
        "file": "ai_money_machine_2026.md",
    },
]


def create_product(product_info: dict) -> dict:
    """Create a Stripe product + price + payment link."""
    print(f"\n  Creating: {product_info['name']}...")

    try:
        product = stripe.Product.create(
            name=product_info["name"],
            description=product_info["description"],
            metadata={"source": "moneybot"},
        )
        print(f"    Product ID: {product.id}")

        price = stripe.Price.create(
            product=product.id,
            unit_amount=int(product_info["price_eur"] * 100),
            currency="eur",
        )
        print(f"    Price ID: {price.id}")

        payment_link = stripe.PaymentLink.create(
            line_items=[{"price": price.id, "quantity": 1}],
            metadata={"source": "moneybot"},
        )
        print(f"    ✅ Payment Link: {payment_link.url}")
        print(f"    💰 Price: €{product_info['price_eur']}")

        return {
            "name": product_info["name"],
            "product_id": product.id,
            "price_id": price.id,
            "payment_link": payment_link.url,
            "price_eur": product_info["price_eur"],
        }

    except stripe.StripeError as e:
        print(f"    ❌ Error: {e}")
        return {"error": str(e)}


def main():
    print("=" * 60)
    print("  MoneyBot — Creating REAL Stripe Products")
    print("=" * 60)

    if not stripe.api_key:
        print("❌ STRIPE_SECRET_KEY not set")
        return

    key_prefix = stripe.api_key[:12]
    mode = "LIVE" if "live" in key_prefix else "TEST"
    print(f"  Stripe mode: {mode} ({key_prefix}...)")

    results = []
    for product in PRODUCTS:
        result = create_product(product)
        results.append(result)

    print("\n" + "=" * 60)
    print("  📋 SUMMARY — All Payment Links")
    print("=" * 60)

    for r in results:
        if "error" not in r:
            print(f"\n  💰 {r['name']}")
            print(f"     €{r['price_eur']} → {r['payment_link']}")

    # Save links to file
    with open("output/payment_links.txt", "w") as f:
        for r in results:
            if "error" not in r:
                f.write(f"{r['name']} | €{r['price_eur']} | {r['payment_link']}\n")

    print(f"\n  Links saved to output/payment_links.txt")
    print(f"  Share these links anywhere — payments go to your Stripe account!")


if __name__ == "__main__":
    main()
