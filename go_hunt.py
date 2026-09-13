#!/usr/bin/env python3
"""MoneyBot — Go hunt freelance contracts on Reddit NOW."""

import asyncio
import subprocess
import sys
import json
import random
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

OUTPUT_DIR = Path(__file__).parent / "output"
CLAUDE_PATH = "/Users/HUGOMORICEAU/.local/bin/claude"
BRAVE_PATH = "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"
SESSION_DIR = "/tmp/brave_moneybot_session"


def claude(prompt):
    r = subprocess.run(
        [CLAUDE_PATH, "-p", prompt, "--output-format", "text", "--model", "haiku"],
        capture_output=True, text=True, timeout=60
    )
    return r.stdout.strip() if r.returncode == 0 else ""


async def main():
    from playwright.async_api import async_playwright

    print("\n  🤖 MoneyBot — REDDIT FREELANCE HUNTER")
    print("  " + "═" * 50)

    pw = await async_playwright().start()
    ctx = await pw.chromium.launch_persistent_context(
        user_data_dir=SESSION_DIR,
        executable_path=BRAVE_PATH,
        headless=False,
        args=["--disable-blink-features=AutomationControlled", "--no-first-run", "--lang=en-US"],
        viewport={"width": 1280, "height": 900},
        locale="en-US",
    )

    page = ctx.pages[0] if ctx.pages else await ctx.new_page()

    # Accept cookies if popup
    try:
        accept = await page.query_selector('button:has-text("Accept"), button:has-text("Tout accepter")')
        if accept:
            await accept.click()
            await asyncio.sleep(1)
    except:
        pass

    # Go to r/forhire new posts
    print("  🔍 Scanning r/forhire...")
    await page.goto("https://www.reddit.com/r/forhire/new/", wait_until="domcontentloaded")
    await asyncio.sleep(4)

    # Accept cookies again if needed
    try:
        accept = await page.query_selector('button:has-text("Accept"), button:has-text("Tout accepter")')
        if accept:
            await accept.click()
            await asyncio.sleep(1)
    except:
        pass

    # Collect all post links from the page
    all_links = await page.evaluate("""
        () => {
            const results = [];
            document.querySelectorAll('a').forEach(a => {
                const text = (a.textContent || '').trim();
                const href = a.href || '';
                if (href.includes('/comments/') && text.length > 15 &&
                    (text.toLowerCase().includes('[hiring]') || text.toLowerCase().includes('hiring'))) {
                    results.push({ title: text.slice(0, 120), url: href });
                }
            });
            // Deduplicate by URL
            const seen = new Set();
            return results.filter(r => {
                if (seen.has(r.url)) return false;
                seen.add(r.url);
                return true;
            });
        }
    """)

    print(f"  📋 Found {len(all_links)} [Hiring] posts\n")

    if not all_links:
        print("  ❌ No hiring posts found. Taking screenshot...")
        await page.screenshot(path="output/screenshots/reddit_no_posts.png")
        await ctx.close()
        await pw.stop()
        return

    applied = 0
    for i, post in enumerate(all_links[:5]):
        title = post["title"]
        url = post["url"]

        print(f"  {'─' * 50}")
        print(f"  📌 {i+1}. {title[:70]}")

        # Check if it's a tech job
        tech_words = ["developer", "python", "javascript", "web", "api", "bot",
                      "automation", "ai", "data", "script", "software", "react",
                      "node", "scraping", "image", "app", "saas", "code"]
        if not any(w in title.lower() for w in tech_words):
            print(f"     ⏭️  Not tech, skipping")
            continue

        # Navigate to post
        await page.goto(url, wait_until="domcontentloaded")
        await asyncio.sleep(3)

        # Get post body
        body = await page.evaluate("""
            () => {
                // Try multiple selectors for post body
                const selectors = [
                    '[data-test-id="post-content"]',
                    '[slot="text-body"]',
                    '.Post .md',
                    '.usertext-body',
                    'div[data-click-id="text"]',
                ];
                for (const sel of selectors) {
                    const el = document.querySelector(sel);
                    if (el && el.innerText.length > 20) return el.innerText.slice(0, 600);
                }
                return '';
            }
        """)

        print(f"     📄 {body[:100]}...")

        # Generate proposal
        print(f"     🧠 Generating proposal...")
        proposal = claude(
            f"You are a freelance developer responding on Reddit r/forhire. "
            f"Write a SHORT comment (50 words max, 3-4 sentences) for this job post. "
            f"Be casual and genuine like a real Redditor, not corporate. "
            f"Mention ONE specific relevant skill. End with 'DM me if interested'. "
            f"Job title: '{title}'. Description: '{body[:200]}'"
        )

        if not proposal or len(proposal) < 15 or "can't" in proposal.lower() or "scam" in proposal.lower():
            print(f"     ⏭️  Skipping (bad proposal)")
            continue

        # Clean proposal - remove any markdown formatting Claude might add
        proposal = proposal.replace("---", "").strip()
        if proposal.startswith('"') and proposal.endswith('"'):
            proposal = proposal[1:-1]

        print(f"     💬 \"{proposal[:80]}...\"")

        # Find comment input and type
        try:
            # Scroll down to comments
            await page.evaluate("window.scrollTo(0, 500)")
            await asyncio.sleep(1)

            # Click on comment area — try multiple approaches
            clicked = False

            # Approach 1: Click on "Add a comment" text/placeholder
            for text in ["Add a comment", "Ajouter un commentaire", "What are your thoughts"]:
                try:
                    el = await page.query_selector(f'text="{text}"')
                    if el and await el.is_visible():
                        await el.click()
                        await asyncio.sleep(1)
                        clicked = True
                        break
                except:
                    continue

            # Approach 2: Click contenteditable div
            if not clicked:
                try:
                    editors = await page.query_selector_all('div[contenteditable="true"]')
                    for ed in editors:
                        if await ed.is_visible():
                            await ed.click()
                            await asyncio.sleep(0.5)
                            clicked = True
                            break
                except:
                    pass

            # Approach 3: Click textarea
            if not clicked:
                try:
                    ta = await page.query_selector('textarea')
                    if ta and await ta.is_visible():
                        await ta.click()
                        clicked = True
                except:
                    pass

            if not clicked:
                print(f"     ⚠️  Can't find comment box")
                # Save proposal anyway
                ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                with open(OUTPUT_DIR / f"reddit_manual_{ts}.md", "w") as f:
                    f.write(f"# MANUAL POST NEEDED\n\n**URL:** {url}\n**Title:** {title}\n\n**Comment:**\n{proposal}\n")
                print(f"     📝 Saved for manual posting → reddit_manual_{ts}.md")
                continue

            # Type the proposal
            await asyncio.sleep(0.5)
            await page.keyboard.type(proposal, delay=random.randint(20, 50))
            await asyncio.sleep(1)

            # Screenshot with comment typed
            await page.screenshot(path=f"output/screenshots/reddit_typed_{i}.png")

            # Click submit
            submitted = False
            for btn_text in ["Comment", "Commenter", "Reply", "Répondre"]:
                try:
                    btns = await page.query_selector_all(f'button')
                    for btn in btns:
                        txt = await btn.inner_text()
                        if btn_text.lower() in txt.lower() and await btn.is_visible():
                            await btn.click()
                            submitted = True
                            await asyncio.sleep(3)
                            break
                    if submitted:
                        break
                except:
                    continue

            if submitted:
                print(f"     ✅ COMMENT POSTED on Reddit!")
                applied += 1
                await page.screenshot(path=f"output/screenshots/reddit_posted_{i}.png")
            else:
                print(f"     ⚠️  Comment typed but submit button not found")
                # Save for manual
                ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                with open(OUTPUT_DIR / f"reddit_typed_{ts}.md", "w") as f:
                    f.write(f"# TYPED ON REDDIT (submit manually)\n\n**URL:** {url}\n\n**Comment:**\n{proposal}\n")

        except Exception as e:
            print(f"     ❌ Error: {str(e)[:80]}")

        await asyncio.sleep(random.uniform(2, 5))

    print(f"\n  {'═' * 50}")
    print(f"  📊 RESULTS: {applied} comments posted, {len(all_links[:5])} posts checked")
    print(f"  🌐 Browser staying open — you can verify the posts")

    await page.screenshot(path="output/screenshots/reddit_hunt_done.png")

    try:
        await asyncio.sleep(600)  # Keep open 10 min
    except:
        pass

    await ctx.close()
    await pw.stop()


if __name__ == "__main__":
    asyncio.run(main())
