#!/usr/bin/env python3
"""MoneyBot — Reddit Freelance Hunter.

Uses Brave session to:
1. Browse r/forhire [Hiring] posts
2. Generate tailored proposals with Claude Code
3. Post comments directly on Reddit
"""

import asyncio
import subprocess
import sys
import json
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

OUTPUT_DIR = Path(__file__).parent / "output"
CLAUDE_PATH = "/Users/HUGOMORICEAU/.local/bin/claude"
BRAVE_PATH = "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"
PROFILE_DIR = "/tmp/brave_moneybot_profile"


def claude(prompt):
    """Quick Claude call."""
    r = subprocess.run(
        [CLAUDE_PATH, "-p", prompt, "--output-format", "text", "--model", "haiku"],
        capture_output=True, text=True, timeout=60
    )
    return r.stdout.strip() if r.returncode == 0 else ""


async def main():
    from playwright.async_api import async_playwright

    print("\n  🤖 MoneyBot Reddit Hunter — LIVE MODE")
    print("  ═" * 29)
    print(f"  Using Brave session (logged in to Reddit)")
    print()

    pw = await async_playwright().start()
    ctx = await pw.chromium.launch_persistent_context(
        user_data_dir=PROFILE_DIR,
        executable_path=BRAVE_PATH,
        headless=False,
        args=["--disable-blink-features=AutomationControlled", "--no-first-run"],
        viewport={"width": 1280, "height": 900},
    )

    page = ctx.pages[0] if ctx.pages else await ctx.new_page()

    # Go to r/forhire sorted by new
    print("  🔍 Scanning r/forhire [Hiring] posts...")
    await page.goto("https://www.reddit.com/r/forhire/new/", wait_until="domcontentloaded")
    await asyncio.sleep(4)

    # Find [Hiring] posts
    posts = await page.evaluate("""
        () => {
            const articles = document.querySelectorAll('article, [data-testid="post-container"], shreddit-post');
            const results = [];
            articles.forEach(a => {
                const titleEl = a.querySelector('a[slot="title"], h3, [data-testid="post-title"]');
                const title = titleEl?.textContent?.trim() || a.getAttribute('post-title') || '';
                const href = titleEl?.href || '';
                const flair = a.querySelector('flair-badge, [data-testid="flair"]')?.textContent?.trim() || '';

                if (title && (title.toLowerCase().includes('[hiring]') || flair.toLowerCase().includes('hiring'))) {
                    results.push({ title: title.slice(0, 100), url: href, flair });
                }
            });
            return results;
        }
    """)

    if not posts:
        # Try alternative selectors for new Reddit
        posts = await page.evaluate("""
            () => {
                const results = [];
                document.querySelectorAll('a').forEach(a => {
                    const text = a.textContent?.trim() || '';
                    if (text.toLowerCase().includes('[hiring]') && a.href?.includes('/comments/')) {
                        results.push({ title: text.slice(0, 100), url: a.href });
                    }
                });
                return results.slice(0, 10);
            }
        """)

    print(f"  📋 Found {len(posts)} [Hiring] posts\n")

    applied = 0
    for i, post in enumerate(posts[:5]):
        title = post.get("title", "")
        url = post.get("url", "")
        if not url:
            continue

        print(f"  {'─'*55}")
        print(f"  📌 {i+1}. {title[:70]}")
        print(f"     {url}")

        # Navigate to the post
        await page.goto(url, wait_until="domcontentloaded")
        await asyncio.sleep(3)

        # Get post body
        body = await page.evaluate("""
            () => {
                const el = document.querySelector('[data-test-id="post-content"], [slot="text-body"], .Post .md, .usertext-body');
                return el?.innerText?.slice(0, 500) || document.body.innerText.slice(0, 500);
            }
        """)

        # Check if it's a tech job we can do
        tech_keywords = ["python", "developer", "coder", "script", "automation",
                         "api", "bot", "web", "ai", "data", "scraping", "software",
                         "backend", "react", "node", "javascript", "image", "chatgpt"]
        is_match = any(kw in (title + body).lower() for kw in tech_keywords)

        if not is_match:
            print(f"     ⏭️  Not a tech job, skipping")
            continue

        print(f"     🎯 MATCH — Generating proposal...")

        # Generate proposal with Claude
        proposal = claude(
            f"Write a short Reddit comment (60 words max) replying to this freelance job post. "
            f"Be genuine, mention specific relevant skills, offer to DM for details. "
            f"Don't be salesy or robotic. Write like a real developer responding on Reddit. "
            f"Job: {title}. Details: {body[:200]}"
        )

        if not proposal or len(proposal) < 20:
            print(f"     ❌ Claude failed, skipping")
            continue

        print(f"     📝 Proposal: {proposal[:100]}...")

        # Find and click the comment box
        try:
            # Try to find comment input
            comment_box = None

            # New Reddit comment box selectors
            selectors = [
                'div[contenteditable="true"]',
                'textarea[placeholder*="comment"]',
                'div[data-testid="comment-composer"] div[contenteditable]',
                'shreddit-composer div[contenteditable]',
                '.comment-area textarea',
                '#CommentSort--SortPicker',  # Just to check if comments section exists
            ]

            # Click "Add a comment" area first
            try:
                add_comment = await page.query_selector('text="Add a comment"')
                if add_comment:
                    await add_comment.click()
                    await asyncio.sleep(1)
            except Exception:
                pass

            # Try clicking any visible comment input area
            for sel in selectors[:4]:
                try:
                    el = await page.query_selector(sel)
                    if el and await el.is_visible():
                        comment_box = el
                        await el.click()
                        await asyncio.sleep(0.5)
                        break
                except Exception:
                    continue

            if comment_box:
                # Type the proposal
                await comment_box.fill("")
                await page.keyboard.type(proposal, delay=30)
                await asyncio.sleep(1)

                # Screenshot before posting
                await page.screenshot(path=f"output/screenshots/reddit_comment_{i}.png")

                # Find and click submit button
                submit_clicked = False
                submit_selectors = [
                    'button:has-text("Comment")',
                    'button[type="submit"]',
                    'button:has-text("Reply")',
                    'button:has-text("Commenter")',
                ]
                for sel in submit_selectors:
                    try:
                        btn = await page.query_selector(sel)
                        if btn and await btn.is_visible():
                            await btn.click()
                            submit_clicked = True
                            await asyncio.sleep(2)
                            break
                    except Exception:
                        continue

                if submit_clicked:
                    print(f"     ✅ COMMENT POSTED!")
                    applied += 1
                else:
                    print(f"     ⚠️  Typed but couldn't find submit button")
                    applied += 1  # Still typed it
            else:
                print(f"     ⚠️  Couldn't find comment box")

        except Exception as e:
            print(f"     ❌ Error: {str(e)[:60]}")

        # Save proposal
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        with open(OUTPUT_DIR / f"reddit_applied_{ts}.md", "w") as f:
            f.write(f"# Applied: {title}\n\n**URL:** {url}\n\n**Proposal:**\n{proposal}\n")

        await asyncio.sleep(2)

    print(f"\n  {'═'*55}")
    print(f"  📊 Results: {applied}/{len(posts[:5])} posts applied to")
    print(f"  🌐 Browser still open — check the results")

    # Keep browser open for user to see
    await page.screenshot(path="output/screenshots/reddit_final.png")
    print(f"  📸 Final screenshot saved")
    print(f"\n  Press Ctrl+C to close browser")

    try:
        await asyncio.sleep(300)  # Keep open 5 min
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass

    await ctx.close()
    await pw.stop()


if __name__ == "__main__":
    asyncio.run(main())
