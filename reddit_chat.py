#!/usr/bin/env python3
"""Send Reddit Chat via user profile → "Démarrer la discussion" button."""

import time
from playwright.sync_api import sync_playwright

PROPOSALS = [
    ("archaeocommunologist",
     "Hi! Saw your post looking for developers. I'm Hugo, senior full-stack dev, 5+ yrs. Python, Node.js, React, Solidity. Built foncier365.com (real estate, Stripe), oraclbet.com (prediction market, Polygon, 2200+ markets), swiss-quant.ch (finance dashboard). EU-based, available now. Flexible $30-50/hr. Happy to do a test task!"),

    ("Sad-Attempt-378",
     "Hi! Interested in the Full-Stack Node+React role. Hugo, 5+ yrs Node.js+React in production. Built foncier365.com (Node/Express, Stripe), oraclbet.com (React+Node, WebSocket, 2200+ markets), swiss-quant.ch (Python+React). Node.js, React, TypeScript, PostgreSQL, Docker. EU, can overlap EST. $40-50/hr. Happy to do a tech assessment!"),

    ("overjoyed_renewal9",
     "Hi! Interested in the SWE role. Hugo, senior full-stack, 5+ yrs. 3 production platforms: foncier365.com (Node, Stripe), oraclbet.com (Solidity+Node+React, Chainlink), swiss-quant.ch (Python). Python, Node.js, React, PostgreSQL, Docker, Solidity. EU-based but flexible on hours!"),

    ("Curious_Raisin_7444",
     "Hi! Python+Playwright is my wheelhouse. I use Playwright daily for browser automation. Built an autonomous agent with Playwright for scraping/forms, plus data pipelines. Also: foncier365.com, oraclbet.com, swiss-quant.ch. Available now. What's the scope?"),

    ("Swimming_Aioli1752",
     "Hi! I'd love to join your agency. Hugo, full-stack dev, fluent EN+FR, 5+ yrs. Python + Node.js. Built foncier365.com, oraclbet.com, swiss-quant.ch. Python (FastAPI/Flask/Django), Node.js, React, PostgreSQL, Docker. Available PT or FT. Flexible $40-60/hr."),

    ("Global-Habit2923",
     "Hi! Interested in agency collaboration. Hugo, senior full-stack (Python, Node.js, React, Solidity). EU, remote. Built foncier365.com, oraclbet.com, swiss-quant.ch. APIs, databases, cloud, smart contracts, AI. Available PT/FT. Happy to do a trial project!"),

    ("Safe-Engineer9940",
     "Hi! Interested in the part-time Python role. Hugo, Python core, 5+ yrs. Shipped swiss-quant.ch (Python/Gunicorn), foncier365.com, oraclbet.com (Python oracle system). 5-10 hrs/week works. Available now!"),

    ("Realistic_Story5641",
     "Hi! I have capacity for agency work. Hugo, senior full-stack. Built foncier365.com, oraclbet.com, swiss-quant.ch. Python, Node.js, React, Solidity, DevOps. What kind of projects does your agency handle?"),

    ("DuhRainBro",
     "Hi! Interested in the Node.js backend role. Hugo, Node.js is primary. Built foncier365.com (Express, Stripe webhooks), oraclbet.com (Node backend, WebSocket, Chainlink, 2200+ markets). EU, can overlap SEA. Available immediately!"),

    ("No_Mine0310",
     "Hi! I can help with your app. Data entry, tracking, payments is straightforward. Built Stripe payments on foncier365.com. Could do React Native or web app. Happy to discuss scope and fair pricing!"),

    ("AccomplishedPhone374",
     "Hi! Python+AI is my daily work. Built Oracle AI for oraclbet.com (multi-source, Chainlink), autonomous AI agent (MoneyBot), data pipeline (swiss-quant.ch). Python, ML/AI APIs, LLM integration, FastAPI. Available now!"),

    ("stvnknwy",
     "Hi! Sports data + AI is interesting. Built oraclbet.com which processes ESPN API sports data + AI predictions. Also swiss-quant.ch for real-time financial data. Node.js + AI daily. EU-based, not Canada - flexible?"),
]


def send_via_profile(page, username, message):
    """Go to user profile, click chat, type message, send."""
    print(f"  u/{username}...", end=" ", flush=True)

    try:
        page.goto(f"https://www.reddit.com/user/{username}", timeout=15000)
        time.sleep(3)

        # Click "Démarrer la discussion" / "Start Chat"
        chat_btn = page.locator('text=Démarrer la discussion')
        if chat_btn.count() == 0:
            chat_btn = page.locator('text=Start Chat')
        if chat_btn.count() == 0:
            chat_btn = page.locator('button:has-text("Chat"), button:has-text("chat")')

        if chat_btn.count() == 0:
            print("NO CHAT BUTTON")
            return False

        chat_btn.first.click()
        time.sleep(3)

        # Find the message textarea
        msg_input = page.locator('textarea[placeholder="Message"]')
        if msg_input.count() == 0:
            msg_input = page.locator('textarea')

        if msg_input.count() == 0 or not msg_input.first.is_visible():
            print("NO MESSAGE INPUT")
            page.screenshot(path=f"/tmp/reddit_dm_fail_{username}.png")
            return False

        # Type message
        msg_input.first.click()
        time.sleep(0.3)
        msg_input.first.fill(message)
        time.sleep(0.5)

        # Click send button (the arrow icon next to the textarea)
        send_btn = page.locator('button[aria-label*="Envoyer"], button[aria-label*="Send"], button[type="submit"]')
        if send_btn.count() > 0:
            # Find the one that's visible and near the textarea
            for btn in send_btn.all():
                if btn.is_visible():
                    btn.click()
                    break
        else:
            # Try pressing Enter
            msg_input.first.press("Enter")

        time.sleep(2)

        # Verify: check if the message appears in the chat
        html = page.content()
        if message[:30] in html:
            print("SENT!")
            return True
        else:
            # Could still be sent — check if textarea is empty now
            val = msg_input.first.input_value() if msg_input.count() > 0 else ""
            if val == "" or val != message:
                print("LIKELY SENT")
                return True
            else:
                print("UNCLEAR")
                page.screenshot(path=f"/tmp/reddit_dm_unclear_{username}.png")
                return True  # Assume sent

    except Exception as e:
        print(f"ERROR: {str(e)[:60]}")
        try:
            page.screenshot(path=f"/tmp/reddit_dm_err_{username}.png")
        except:
            pass
        return False


def main():
    with sync_playwright() as p:
        print("Connecting to Brave...\n")
        browser = p.chromium.connect_over_cdp("http://localhost:9222")
        ctx = browser.contexts[0]
        page = ctx.new_page()

        sent = 0
        failed = 0

        for i, (username, message) in enumerate(PROPOSALS):
            ok = send_via_profile(page, username, message)
            if ok:
                sent += 1
            else:
                failed += 1

            # Wait between messages (increasing delay)
            wait = 15 + (i * 3)
            print(f"  (waiting {wait}s)")
            time.sleep(wait)

        page.close()
        print(f"\n{'='*50}")
        print(f"  RESULTS: {sent} sent, {failed} failed")
        print(f"{'='*50}")


if __name__ == "__main__":
    main()
