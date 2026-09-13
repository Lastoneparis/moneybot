#!/usr/bin/env python3
"""Send Reddit DMs via Brave browser — new Reddit UI."""

import time
from playwright.sync_api import sync_playwright

PROPOSALS = [
    ("archaeocommunologist", "Full-Stack Developer — Available for Long-Term Collaboration",
     "Hi! Saw your post looking for developers for long-term collaboration.\n\nI'm Hugo — senior full-stack developer, 5+ years experience. I work with Python, Node.js, React, PostgreSQL, and Solidity daily.\n\nWhat I've built and deployed to production:\n- foncier365.com — real estate platform (Node.js, Stripe payments, admin panel, i18n)\n- oraclbet.com — prediction market on Polygon (smart contracts, Chainlink oracles, 2200+ markets)\n- swiss-quant.ch — financial dashboard (Python, real-time data)\n\nI'm based in EU, fluent in English and French, available immediately for remote work. Happy to do a test task or quick call.\n\nRate: flexible within your $30-50/hr range depending on scope."),

    ("Sad-Attempt-378", "Full-Stack Node.js + React Developer — Available Now",
     "Hi! I'm interested in the Full-Stack Developer position.\n\nI'm Hugo — 5+ years with Node.js and React in production. Based in EU (can work EST overlap).\n\nRecent production work:\n- foncier365.com — Full-stack Node.js/Express + React, Stripe integration\n- oraclbet.com — React frontend + Node.js API, WebSocket, 2200+ live markets\n- swiss-quant.ch — Python backend + React dashboard, real-time financial data\n\nStrong with: Node.js, React, TypeScript, PostgreSQL, REST APIs, WebSocket, Docker, CI/CD.\n\nAvailable immediately, $40-50/hr works for me. Happy to do a technical assessment."),

    ("overjoyed_renewal9", "Software Engineer Application — Senior Full-Stack Dev",
     "Hi! I'm interested in the Software Engineer role.\n\nI'm Hugo, senior full-stack dev with 5+ years experience. I've built and shipped 3 production platforms:\n- foncier365.com (Node.js/Express, SQLite, Stripe, full admin)\n- oraclbet.com (Solidity + Node.js + React, Chainlink oracles, on Polygon)\n- swiss-quant.ch (Python/Gunicorn, financial data, Nginx)\n\nStrong across the stack: Python, Node.js, React, PostgreSQL, Docker, AWS, Solidity.\n\nNote: I'm EU-based but flexible on hours. If US-only is strict, I understand. Otherwise happy to discuss."),

    ("Curious_Raisin_7444", "Python + Playwright Developer — Available Immediately",
     "Hi! This is exactly my wheelhouse — I've built multiple Python + Playwright automation systems.\n\nI'm Hugo, senior dev. I use Playwright daily for browser automation (scraping, testing, form filling). Also strong with Python async, Selenium, and headless browsers.\n\nRecent relevant work:\n- Built an autonomous agent that uses Playwright for web scraping and form submission\n- Automated data collection pipelines in Python\n- Full-stack dev: foncier365.com, oraclbet.com, swiss-quant.ch\n\nAvailable now, can start immediately. What's the scope of the project?"),

    ("Swimming_Aioli1752", "Full-Stack Python Developer — Ready to Join Your Agency",
     "Hi! I'd love to join your agency team.\n\nI'm Hugo — full-stack developer, fluent English + French, 5+ years experience. Python is my primary language alongside Node.js.\n\nProduction apps I've built:\n- foncier365.com — real estate platform, full-stack\n- oraclbet.com — prediction market (Python + Node.js + Solidity)\n- swiss-quant.ch — Python financial dashboard\n\nStack: Python (FastAPI, Flask, Django), Node.js, React, PostgreSQL, Docker, AWS.\n\nAvailable for part-time or full-time, remote. Rate flexible within $40-60/hr."),

    ("Global-Habit2923", "Senior Full-Stack Developer — Interested in Agency Collaboration",
     "Hi! Interested in joining your agency for ongoing collaboration.\n\nI'm Hugo — senior full-stack developer (Python, Node.js, React, Solidity). Based in EU, available remote.\n\nI've built production SaaS/web apps:\n- foncier365.com — real estate platform\n- oraclbet.com — decentralized prediction market\n- swiss-quant.ch — financial dashboard\n\nComfortable with: APIs, databases, cloud deployment, smart contracts, AI integrations.\n\nAvailable for part-time or full-time. Happy to discuss scope and start with a trial project."),

    ("Safe-Engineer9940", "Python Developer — Available Part-Time",
     "Hi! I'm interested in the part-time Python developer role.\n\nI'm Hugo — Python is my core language. 5+ years experience, currently building production apps.\n\nWhat I've shipped:\n- swiss-quant.ch — Python/Gunicorn financial dashboard\n- foncier365.com — Node.js + Python tooling\n- oraclbet.com — Python oracle system + Node.js backend\n\n5-10 hours/week fits my schedule. Available to start immediately. Happy to do a test task."),

    ("Realistic_Story5641", "Senior Dev — Interested in Agency Projects",
     "Hi! This sounds like a good fit — I have a full-time workload but capacity for agency work.\n\nI'm Hugo, senior full-stack dev. Built 3 production platforms (foncier365.com, oraclbet.com, swiss-quant.ch). Strong with Python, Node.js, React, Solidity, DevOps.\n\nI can take on client projects part-time. What kind of projects does your agency handle?"),

    ("DuhRainBro", "Node.js Backend Engineer — Available Immediately",
     "Hi! I'm interested in the backend engineer role.\n\nI'm Hugo — Node.js is one of my primary languages. I've built and shipped production APIs and backends:\n- foncier365.com — Express.js API, SQLite, Stripe webhooks, full admin\n- oraclbet.com — Node.js backend, WebSocket, Chainlink integration, 2200+ markets\n\nI'm EU-based (can overlap with SEA hours). Strong with Node.js, TypeScript, API design, databases. Available immediately."),

    ("No_Mine0310", "App Developer — Can Help With Your Student Project",
     "Hi! I can help with your app. Data entry, usage tracking, and payments is straightforward — I've built payment systems before (Stripe integration on foncier365.com).\n\nI'm Hugo, full-stack developer. I could build this as a React Native app or a web app depending on your needs. Happy to discuss scope and give you a fair price for a student budget."),

    ("AccomplishedPhone374", "AI-Focused Python Developer — Available Now",
     "Hi! I'm interested in the AI-focused Python developer role.\n\nI'm Hugo — Python + AI is my daily work. I've built:\n- Oracle AI system for oraclbet.com (multi-source AI resolution, Chainlink integration)\n- Autonomous AI agent (MoneyBot — uses LLMs for decision-making)\n- Financial data pipeline (swiss-quant.ch)\n\nStrong with: Python, ML/AI APIs, LLM integration, data pipelines, FastAPI, automation.\n\nAvailable immediately, rate flexible. Happy to discuss the role."),

    ("stvnknwy", "Node.js + Sports Data + AI Developer",
     "Hi! The sports data + AI combo is interesting.\n\nI'm Hugo — I work with Node.js and AI daily. Built oraclbet.com which processes live sports data from ESPN API and uses AI for market predictions. Also built swiss-quant.ch for real-time financial data.\n\nNote: I'm EU-based, not Canada. If that's flexible, I'd love to discuss. If Canada-only is firm, I understand."),
]


def send_dm(page, username, subject, message):
    """Send DM via new reddit compose page."""
    print(f"  u/{username}...", end=" ", flush=True)

    page.goto(f"https://www.reddit.com/message/compose/?to={username}", timeout=20000)
    time.sleep(3)

    # Fill subject (Titre)
    title_input = page.locator('input[name="message-title"]')
    if title_input.count() == 0:
        print("NO FORM")
        page.screenshot(path=f"/tmp/reddit_dm_fail_{username}.png")
        return False

    title_input.fill(subject)
    time.sleep(0.5)

    # Fill message
    msg_area = page.locator('textarea[name="message-content"]')
    if msg_area.count() > 0:
        msg_area.fill(message)
    else:
        print("NO MESSAGE FIELD")
        return False
    time.sleep(0.5)

    # Click Envoyer / Send button
    send_btn = page.locator('button:has-text("Envoyer"), button:has-text("Send")')
    if send_btn.count() == 0:
        # Try any submit button near the form
        send_btn = page.locator('button[type="submit"]')

    if send_btn.count() > 0:
        send_btn.first.click()
        time.sleep(4)

        # Check result
        url_after = page.url
        html = page.content()

        if "your message has been delivered" in html.lower() or "/message/sent" in url_after:
            print("SENT!")
            return True
        elif "you are doing that too much" in html.lower() or "try again" in html.lower():
            print("RATE LIMITED")
            return "ratelimit"
        elif "captcha" in html.lower() and "g-recaptcha-response" in html:
            # reCAPTCHA might be invisible — check if page changed
            if url_after != page.url or "sent" in html.lower():
                print("SENT (captcha was invisible)")
                return True
            # Try checking if we got redirected
            page.screenshot(path=f"/tmp/reddit_dm_captcha_{username}.png")
            print("CAPTCHA BLOCK")
            return "captcha"
        else:
            # Check if the form is still there (meaning it didn't send)
            if page.locator('input[name="message-title"]').count() > 0:
                # Form still visible — likely failed
                page.screenshot(path=f"/tmp/reddit_dm_unknown_{username}.png")
                print(f"FAILED (form still visible)")
                return False
            else:
                print("LIKELY SENT (form gone)")
                return True
    else:
        print("NO SEND BUTTON")
        return False


def main():
    with sync_playwright() as p:
        print("Connecting to Brave...\n")
        browser = p.chromium.connect_over_cdp("http://localhost:9222")
        ctx = browser.contexts[0]
        page = ctx.new_page()

        sent = 0
        failed = 0
        stopped = False

        for i, (username, subject, message) in enumerate(PROPOSALS):
            if stopped:
                break

            result = send_dm(page, username, subject, message)

            if result is True:
                sent += 1
            elif result == "ratelimit":
                print(f"  Rate limited — waiting 120s then retrying...")
                time.sleep(120)
                result2 = send_dm(page, username, subject, message)
                if result2 is True:
                    sent += 1
                else:
                    failed += 1
                    if result2 == "captcha":
                        print("  CAPTCHA after rate limit — stopping")
                        stopped = True
            elif result == "captcha":
                print("  CAPTCHA — stopping to avoid ban")
                stopped = True
            else:
                failed += 1

            if not stopped:
                wait = 15 + (i * 3)  # 15s, 18s, 21s... increasing delay
                print(f"  (waiting {wait}s)")
                time.sleep(wait)

        page.close()
        print(f"\n  DONE: {sent} sent, {failed} failed, {len(PROPOSALS) - sent - failed} skipped")


if __name__ == "__main__":
    main()
