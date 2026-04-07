# MoneyBot 🤖💰

> Autonomous AI agent that generates passive income 24/7.

**MoneyBot** is an agentic system that analyzes your profile, selects the best revenue strategy, creates content, manages distribution, and tracks earnings — all autonomously. You earn 85%, the creator takes 15%.

Built for the **GOSIM Agentic Hackathon** at Station F, Paris (May 2026).

## Architecture

```
User (Telegram/Discord/Web)
        │
   Orchestrator (Observe → Plan → Act → Reflect)
        │
   ┌────┼────────┼──────────┐
Planner  Executor  Marketer  Accountant
```

**4 Sub-Agents:**
- **PlannerAgent** — Analyzes profile, selects strategy, creates action plans
- **ExecutorAgent** — Creates content, browses web, calls APIs
- **MarketerAgent** — Posts to social media, manages affiliates, optimizes SEO
- **AccountantAgent** — Tracks revenue, applies 85/15 split, generates reports

## Quick Start

```bash
# Clone
git clone https://github.com/yourusername/moneybot.git
cd moneybot

# Setup
cp .env.example .env
# Edit .env with your API keys

# Install
pip install -r requirements.txt
playwright install chromium

# Initialize DB
python -c "from config.database import init_db; init_db()"

# Run Telegram Bot
python -m frontend.telegram_bot

# Run Dashboard (separate terminal)
streamlit run frontend/dashboard.py
```

## Docker

```bash
docker-compose up -d
```

## Revenue Strategies

| Strategy | Time to Revenue | Monthly Potential |
|----------|----------------|-------------------|
| Content Monetization | 1-7 days | €200-2000 |
| Digital Products | 3-14 days | €500-5000 |
| Opportunity Arbitrage | 1-3 days | €300-3000 |
| Freelance Automation | 3-7 days | €500-5000 |

## Stack

- **Framework**: MoFA + LangGraph
- **LLMs**: GLM-4, Kimi, MiniMax (hackathon), Claude/GPT fallback
- **Database**: SQLite + ChromaDB
- **Interface**: Telegram Bot + Streamlit Dashboard
- **Payments**: Stripe Connect
- **Browser**: Playwright

## License

MIT — Built at GOSIM Agentic Hackathon, Station F, Paris.
