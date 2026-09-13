#!/usr/bin/env python3
"""
Fiverr Delivery Bot — Takes a client brief, produces the deliverable.

Usage:
  python3 fiverr_bot.py "Build a Python script that scrapes Amazon prices for a list of ASINs"
  python3 fiverr_bot.py --type scraper "Scrape all job listings from indeed.com for 'python developer' in New York"
  python3 fiverr_bot.py --type bot "Telegram bot that sends daily crypto prices"
  python3 fiverr_bot.py --type api "REST API for a todo app with auth"
  python3 fiverr_bot.py --type article "SEO article about best Python frameworks 2026"
  python3 fiverr_bot.py --type resume "Software engineer, 5 years, Python/React, looking for FAANG"
  python3 fiverr_bot.py --interactive  (chat mode — paste client brief, get deliverable)

Output goes to ./deliveries/<order_id>/
"""

import sys
import os
import subprocess
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

CLAUDE = "/Users/HUGOMORICEAU/.local/bin/claude"
DELIVERIES = Path(__file__).parent / "deliveries"
DELIVERIES.mkdir(exist_ok=True)


def generate(prompt, timeout=180):
    """Call Claude to generate content."""
    try:
        r = subprocess.run(
            [CLAUDE, "-p", prompt, "--output-format", "text"],
            capture_output=True, text=True, timeout=timeout
        )
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except subprocess.TimeoutExpired:
        print("  ⚠️  Generation timed out, retrying with shorter prompt...")
        try:
            r = subprocess.run(
                [CLAUDE, "-p", prompt[:2000] + "\n\nBe concise.", "--output-format", "text", "--model", "sonnet"],
                capture_output=True, text=True, timeout=120
            )
            if r.returncode == 0:
                return r.stdout.strip()
        except:
            pass
    except Exception as e:
        print(f"  ❌ Error: {e}")
    return ""


def detect_type(brief):
    """Auto-detect the type of work from the brief."""
    brief_lower = brief.lower()

    if any(k in brief_lower for k in ["scrap", "crawl", "extract data", "parse website", "pull data from"]):
        return "scraper"
    if any(k in brief_lower for k in ["telegram bot", "discord bot", "slack bot", "chatbot", "whatsapp bot"]):
        return "bot"
    if any(k in brief_lower for k in ["api", "rest api", "endpoint", "backend service"]):
        return "api"
    if any(k in brief_lower for k in ["article", "blog post", "seo", "write about", "content"]):
        return "article"
    if any(k in brief_lower for k in ["resume", "cv ", "curriculum", "cover letter"]):
        return "resume"
    if any(k in brief_lower for k in ["smart contract", "solidity", "erc20", "erc721", "nft contract"]):
        return "contract"
    if any(k in brief_lower for k in ["landing page", "html page", "website", "web page"]):
        return "webpage"
    if any(k in brief_lower for k in ["email template", "newsletter", "html email"]):
        return "email_template"
    if any(k in brief_lower for k in ["data analysis", "csv", "excel", "spreadsheet", "report", "dashboard"]):
        return "data"
    if any(k in brief_lower for k in ["automat", "workflow", "cron", "schedule", "pipeline"]):
        return "automation"
    # Default: general script
    return "script"


def create_order_dir(order_type):
    """Create a unique order directory."""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    order_id = f"{order_type}_{ts}"
    order_dir = DELIVERIES / order_id
    order_dir.mkdir(parents=True, exist_ok=True)
    return order_dir, order_id


# ─── DELIVERABLE GENERATORS ──────────────────────────────────────

def deliver_script(brief, order_dir):
    """Generate a Python script."""
    print("  🐍 Generating Python script...")

    code = generate(f"""Write a complete, production-ready Python script for this client request:

{brief}

Requirements:
- Include all necessary imports
- Add proper error handling
- Add clear comments explaining the code
- Include a if __name__ == "__main__": block
- Add a requirements section in comments at the top listing pip packages needed
- Make it immediately runnable
- Include example usage in comments

Output ONLY the Python code, nothing else.""")

    if not code:
        return False

    # Clean markdown wrappers
    code = code.replace("```python", "").replace("```", "").strip()

    # Save main script
    (order_dir / "main.py").write_text(code)

    # Extract requirements
    reqs = set()
    for line in code.split("\n"):
        if "import " in line:
            pkg = line.split("import ")[-1].split(".")[0].split(" as ")[0].strip()
            stdlib = {"os","sys","json","re","time","datetime","pathlib","hashlib","csv",
                     "math","random","collections","itertools","functools","io","shutil",
                     "tempfile","subprocess","threading","argparse","logging","unittest",
                     "typing","dataclasses","enum","abc","copy","pprint","textwrap",
                     "urllib","http","email","html","xml","sqlite3","socket","ssl",
                     "asyncio","concurrent","multiprocessing","signal","struct","base64"}
            if pkg and pkg not in stdlib:
                reqs.add(pkg)

    if reqs:
        (order_dir / "requirements.txt").write_text("\n".join(sorted(reqs)))

    # Generate README
    readme = generate(f"""Write a short README.md for this Python script:

Client request: {brief}

Include:
- What it does (2-3 sentences)
- How to install dependencies
- How to run it
- Example output

Keep it under 50 lines. Output ONLY the markdown.""")

    if readme:
        (order_dir / "README.md").write_text(readme.replace("```markdown", "").replace("```", "").strip())

    print(f"  ✅ Script delivered: {order_dir}/main.py")
    return True


def deliver_scraper(brief, order_dir):
    """Generate a web scraper."""
    print("  🕷️  Generating web scraper...")

    code = generate(f"""Write a complete Python web scraper for this client request:

{brief}

Requirements:
- Use httpx + BeautifulSoup4 (prefer over selenium for speed)
- If the site needs JavaScript rendering, use playwright
- Add proper error handling and retries
- Add rate limiting (1-2 second delays between requests)
- Respect robots.txt
- Output results to both CSV and JSON
- Add command-line arguments for customization
- Include User-Agent rotation
- Add progress logging
- Handle pagination if needed

Output ONLY the Python code.""")

    if not code:
        return False

    code = code.replace("```python", "").replace("```", "").strip()
    (order_dir / "scraper.py").write_text(code)
    (order_dir / "requirements.txt").write_text("httpx\nbeautifulsoup4\nlxml\nplaywright\n")

    readme = f"""# Web Scraper

## Client Request
{brief}

## Setup
```bash
pip install -r requirements.txt
python -m playwright install chromium  # Only if JS rendering needed
```

## Usage
```bash
python scraper.py
```

## Output
- `output.csv` — Results in CSV format
- `output.json` — Results in JSON format

## Notes
- Includes rate limiting (1-2s between requests)
- Handles errors and retries automatically
- Rotates User-Agent headers
"""
    (order_dir / "README.md").write_text(readme)

    print(f"  ✅ Scraper delivered: {order_dir}/scraper.py")
    return True


def deliver_bot(brief, order_dir):
    """Generate a Telegram/Discord bot."""
    print("  🤖 Generating bot...")

    bot_type = "Telegram" if "telegram" in brief.lower() else "Discord" if "discord" in brief.lower() else "Telegram"

    code = generate(f"""Write a complete {bot_type} bot in Python for this client request:

{brief}

Requirements:
- Use python-telegram-bot library (for Telegram) or discord.py (for Discord)
- Include all command handlers
- Add proper error handling
- Include a config section for the bot token (via environment variable)
- Add logging
- Include inline keyboard buttons where appropriate
- Make it production-ready
- Add a /start and /help command

Output ONLY the Python code.""")

    if not code:
        return False

    code = code.replace("```python", "").replace("```", "").strip()
    (order_dir / "bot.py").write_text(code)

    if "telegram" in bot_type.lower():
        (order_dir / "requirements.txt").write_text("python-telegram-bot>=20.0\nhttpx\n")
    else:
        (order_dir / "requirements.txt").write_text("discord.py>=2.0\nhttpx\n")

    env_example = f"BOT_TOKEN=your_{bot_type.lower()}_bot_token_here\n"
    (order_dir / ".env.example").write_text(env_example)

    readme = generate(f"""Write a README.md for a {bot_type} bot:
Request: {brief}
Include: setup instructions, how to get a bot token, how to run, list of commands.
Under 40 lines. Output ONLY markdown.""")
    if readme:
        (order_dir / "README.md").write_text(readme.replace("```markdown", "").replace("```", "").strip())

    print(f"  ✅ Bot delivered: {order_dir}/bot.py")
    return True


def deliver_api(brief, order_dir):
    """Generate a REST API."""
    print("  🔌 Generating API...")

    code = generate(f"""Write a complete REST API in Python using FastAPI for this client request:

{brief}

Requirements:
- Use FastAPI + uvicorn
- Include proper request/response models (Pydantic)
- Add authentication (JWT or API key)
- Add input validation
- Include CORS middleware
- Add Swagger docs (automatic with FastAPI)
- Include error handling
- Add example database (SQLite with SQLAlchemy or just in-memory dict)
- Include rate limiting
- Make it production-ready

Output ONLY the Python code.""")

    if not code:
        return False

    code = code.replace("```python", "").replace("```", "").strip()
    (order_dir / "main.py").write_text(code)
    (order_dir / "requirements.txt").write_text("fastapi\nuvicorn\npydantic\nsqlalchemy\npython-jose[cryptography]\npasslib[bcrypt]\n")

    dockerfile = """FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
"""
    (order_dir / "Dockerfile").write_text(dockerfile)

    readme = generate(f"""Write a README.md for a FastAPI REST API:
Request: {brief}
Include: setup, run locally, API endpoints list, Docker usage, example curl commands.
Under 50 lines. Output ONLY markdown.""")
    if readme:
        (order_dir / "README.md").write_text(readme.replace("```markdown", "").replace("```", "").strip())

    print(f"  ✅ API delivered: {order_dir}/main.py")
    return True


def deliver_article(brief, order_dir):
    """Generate an SEO-optimized article."""
    print("  ✍️  Generating article...")

    article = generate(f"""Write a professional, SEO-optimized article for this client request:

{brief}

Requirements:
- 1500-2500 words
- Include an engaging title (H1)
- Use proper heading hierarchy (H2, H3)
- Include a meta description (under 160 chars)
- Add internal linking suggestions
- Include a FAQ section at the end (4-5 questions)
- Use short paragraphs (2-3 sentences max)
- Include bullet points and numbered lists
- Write in a professional but engaging tone
- Naturally include relevant keywords
- Add a conclusion with a call-to-action

Output the article in Markdown format.""")

    if not article:
        return False

    (order_dir / "article.md").write_text(article)

    # Also create HTML version
    html = generate(f"""Convert this markdown article to clean HTML with inline CSS styling:

{article[:3000]}

Use a clean, modern design with good typography. Include the meta description in a <meta> tag.
Output ONLY the complete HTML document.""")

    if html:
        html = html.replace("```html", "").replace("```", "").strip()
        (order_dir / "article.html").write_text(html)

    print(f"  ✅ Article delivered: {order_dir}/article.md")
    return True


def deliver_resume(brief, order_dir):
    """Generate a professional resume."""
    print("  📄 Generating resume...")

    resume_html = generate(f"""Create a professional, ATS-optimized resume in HTML format.

Client info: {brief}

Requirements:
- Clean, modern design with print-friendly CSS
- ATS-friendly structure (no tables, semantic HTML)
- Sections: Contact, Summary, Experience, Skills, Education
- If the client didn't provide details, create realistic placeholder content
  that matches their described background
- Use action verbs and quantified achievements
- Include a skills section with both technical and soft skills
- Make it look great when printed to PDF

Output ONLY the complete HTML document with inline CSS.""")

    if not resume_html:
        return False

    resume_html = resume_html.replace("```html", "").replace("```", "").strip()
    (order_dir / "resume.html").write_text(resume_html)

    # Also create a plain text version
    resume_txt = generate(f"""Create a plain text version of this resume for ATS systems.
Client info: {brief}
Use simple formatting: ALL CAPS for headers, dashes for bullets.
Output ONLY the text.""")

    if resume_txt:
        (order_dir / "resume.txt").write_text(resume_txt)

    print(f"  ✅ Resume delivered: {order_dir}/resume.html")
    return True


def deliver_contract(brief, order_dir):
    """Generate a Solidity smart contract."""
    print("  ⛓️  Generating smart contract...")

    code = generate(f"""Write a complete Solidity smart contract for this client request:

{brief}

Requirements:
- Solidity ^0.8.20
- Use OpenZeppelin contracts where appropriate
- Include NatSpec documentation
- Add access control (Ownable or AccessControl)
- Include events for all state changes
- Add reentrancy protection where needed
- Include a comprehensive test file (Hardhat/Foundry)
- Add deployment script

Output the Solidity contract code ONLY.""")

    if not code:
        return False

    code = code.replace("```solidity", "").replace("```", "").strip()
    (order_dir / "contracts").mkdir(exist_ok=True)
    (order_dir / "contracts" / "Contract.sol").write_text(code)

    # Generate test file
    test = generate(f"""Write Hardhat tests (JavaScript) for this Solidity contract:
{code[:2000]}
Include: deployment test, all function tests, edge cases, event tests.
Output ONLY the JavaScript test code.""")

    if test:
        test = test.replace("```javascript", "").replace("```", "").strip()
        (order_dir / "test").mkdir(exist_ok=True)
        (order_dir / "test" / "Contract.test.js").write_text(test)

    # Hardhat config
    (order_dir / "hardhat.config.js").write_text("""require("@nomicfoundation/hardhat-toolbox");
module.exports = { solidity: "0.8.20" };
""")
    (order_dir / "package.json").write_text(json.dumps({
        "devDependencies": {
            "@nomicfoundation/hardhat-toolbox": "^4.0.0",
            "hardhat": "^2.19.0",
            "@openzeppelin/contracts": "^5.0.0"
        }
    }, indent=2))

    print(f"  ✅ Contract delivered: {order_dir}/contracts/Contract.sol")
    return True


def deliver_webpage(brief, order_dir):
    """Generate a landing page / website."""
    print("  🌐 Generating webpage...")

    html = generate(f"""Create a complete, modern landing page for this client request:

{brief}

Requirements:
- Single HTML file with inline CSS and JavaScript
- Mobile-responsive design
- Modern, clean aesthetic
- Include: hero section, features, testimonials, CTA, footer
- Smooth scroll navigation
- CSS animations on scroll
- Contact form (frontend only)
- Fast loading (no external dependencies except Google Fonts)

Output ONLY the complete HTML document.""")

    if not html:
        return False

    html = html.replace("```html", "").replace("```", "").strip()
    (order_dir / "index.html").write_text(html)

    print(f"  ✅ Webpage delivered: {order_dir}/index.html")
    return True


def deliver_automation(brief, order_dir):
    """Generate an automation script/workflow."""
    print("  ⚙️  Generating automation...")

    code = generate(f"""Write a complete Python automation script for this client request:

{brief}

Requirements:
- Include scheduling (using schedule library or cron instructions)
- Add logging to file
- Add error handling with notifications (email or console)
- Include configuration via environment variables or config file
- Add retry logic for network operations
- Make it run as a daemon/service
- Include a systemd service file or PM2 ecosystem file

Output ONLY the Python code.""")

    if not code:
        return False

    code = code.replace("```python", "").replace("```", "").strip()
    (order_dir / "automation.py").write_text(code)
    (order_dir / "requirements.txt").write_text("schedule\nhttpx\npython-dotenv\n")
    (order_dir / ".env.example").write_text("# Add your configuration here\nLOG_LEVEL=INFO\n")

    readme = generate(f"""Write a short README for this automation script:
Request: {brief}
Include: what it does, setup, how to run, how to schedule.
Under 30 lines. Markdown only.""")
    if readme:
        (order_dir / "README.md").write_text(readme.replace("```markdown", "").replace("```", "").strip())

    print(f"  ✅ Automation delivered: {order_dir}/automation.py")
    return True


def deliver_data(brief, order_dir):
    """Generate data analysis script."""
    print("  📊 Generating data analysis...")
    return deliver_script(brief + "\n\nUse pandas for data processing. Output charts with matplotlib. Save results to CSV.", order_dir)


def deliver_email_template(brief, order_dir):
    """Generate HTML email template."""
    print("  📧 Generating email template...")

    html = generate(f"""Create a professional HTML email template for this client request:

{brief}

Requirements:
- Table-based layout (for email client compatibility)
- Inline CSS only
- Mobile-responsive with media queries
- Works in Gmail, Outlook, Apple Mail
- Include header, body, CTA button, footer
- Use web-safe fonts
- Max width 600px
- Include unsubscribe link placeholder

Output ONLY the complete HTML email code.""")

    if not html:
        return False

    html = html.replace("```html", "").replace("```", "").strip()
    (order_dir / "email_template.html").write_text(html)

    print(f"  ✅ Email template delivered: {order_dir}/email_template.html")
    return True


# ─── DISPATCH ─────────────────────────────────────────────────────

DELIVERERS = {
    "script": deliver_script,
    "scraper": deliver_scraper,
    "bot": deliver_bot,
    "api": deliver_api,
    "article": deliver_article,
    "resume": deliver_resume,
    "contract": deliver_contract,
    "webpage": deliver_webpage,
    "automation": deliver_automation,
    "data": deliver_data,
    "email_template": deliver_email_template,
}


def process_order(brief, forced_type=None):
    """Process a client order: detect type, generate deliverable, package it."""
    print(f"\n{'='*60}")
    print(f"  📦 NEW ORDER")
    print(f"{'='*60}")
    print(f"  Brief: {brief[:200]}{'...' if len(brief) > 200 else ''}")

    # Detect type
    order_type = forced_type or detect_type(brief)
    print(f"  Type: {order_type}")

    # Create order directory
    order_dir, order_id = create_order_dir(order_type)
    print(f"  Order ID: {order_id}")
    print(f"  Output: {order_dir}")
    print()

    # Save brief
    (order_dir / "CLIENT_BRIEF.txt").write_text(brief)

    # Generate deliverable
    deliverer = DELIVERERS.get(order_type, deliver_script)
    success = deliverer(brief, order_dir)

    if success:
        # List files
        print(f"\n  📁 Deliverable files:")
        for f in sorted(order_dir.rglob("*")):
            if f.is_file():
                size = f.stat().st_size
                print(f"     {f.relative_to(order_dir)} ({size:,} bytes)")

        # Create ZIP for easy delivery
        zip_path = DELIVERIES / f"{order_id}"
        shutil.make_archive(str(zip_path), 'zip', str(order_dir))
        print(f"\n  📦 ZIP: {zip_path}.zip")

        print(f"\n  ✅ ORDER COMPLETE — Ready to deliver!")
        print(f"  📂 Files: {order_dir}")
        print(f"  📦 ZIP: {zip_path}.zip")
    else:
        print(f"\n  ❌ ORDER FAILED — Could not generate deliverable")

    return success, order_dir


# ─── INTERACTIVE MODE ─────────────────────────────────────────────

def interactive_mode():
    """Chat mode — paste client brief, get deliverable."""
    print("""
╔══════════════════════════════════════════════════════════════╗
║  Fiverr Delivery Bot — Interactive Mode                      ║
║                                                              ║
║  Paste the client's request, press Enter twice to process.   ║
║  Type 'quit' to exit.                                        ║
║                                                              ║
║  Auto-detects: script, scraper, bot, api, article, resume,   ║
║  contract, webpage, automation, data, email_template         ║
╚══════════════════════════════════════════════════════════════╝
""")

    while True:
        print("\n📝 Paste client brief (Enter twice to submit, 'quit' to exit):")
        lines = []
        empty_count = 0
        while True:
            try:
                line = input()
            except EOFError:
                break
            if line.strip().lower() == "quit":
                print("Bye!")
                return
            if line.strip() == "":
                empty_count += 1
                if empty_count >= 2:
                    break
            else:
                empty_count = 0
            lines.append(line)

        brief = "\n".join(lines).strip()
        if not brief:
            continue

        process_order(brief)


# ─── MAIN ─────────────────────────────────────────────────────────

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python3 fiverr_bot.py 'client brief here'")
        print("  python3 fiverr_bot.py --type scraper 'scrape product prices from...'")
        print("  python3 fiverr_bot.py --interactive")
        print()
        print("Types: script, scraper, bot, api, article, resume, contract, webpage, automation, data, email_template")
        sys.exit(1)

    if "--interactive" in sys.argv:
        interactive_mode()
    else:
        forced_type = None
        brief_parts = []

        i = 1
        while i < len(sys.argv):
            if sys.argv[i] == "--type" and i + 1 < len(sys.argv):
                forced_type = sys.argv[i + 1]
                i += 2
            else:
                brief_parts.append(sys.argv[i])
                i += 1

        brief = " ".join(brief_parts)
        if brief:
            process_order(brief, forced_type)
        else:
            print("Error: No brief provided")
            sys.exit(1)
