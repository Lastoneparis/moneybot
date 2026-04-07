"""MoneyBot configuration."""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Paths
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# Database
DATABASE_PATH = os.getenv("DATABASE_PATH", str(DATA_DIR / "moneybot.db"))
CHROMA_PATH = os.getenv("CHROMA_PATH", str(DATA_DIR / "chroma"))

# LLM
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "zhipu")  # zhipu, kimi, minimax, openai, anthropic
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ZHIPU_API_KEY = os.getenv("ZHIPU_API_KEY", "")

# Telegram
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CREATOR_CHAT_ID = os.getenv("TELEGRAM_CREATOR_CHAT_ID", "")

# Stripe
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "")
STRIPE_CONNECT_ACCOUNT_ID = os.getenv("STRIPE_CONNECT_ACCOUNT_ID", "")

# Twitter
TWITTER_API_KEY = os.getenv("TWITTER_API_KEY", "")
TWITTER_API_SECRET = os.getenv("TWITTER_API_SECRET", "")
TWITTER_ACCESS_TOKEN = os.getenv("TWITTER_ACCESS_TOKEN", "")
TWITTER_ACCESS_SECRET = os.getenv("TWITTER_ACCESS_SECRET", "")

# Revenue
CREATOR_REVENUE_SHARE = float(os.getenv("CREATOR_REVENUE_SHARE", "0.15"))

# Agent
AGENT_LOOP_INTERVAL = int(os.getenv("AGENT_LOOP_INTERVAL", "300"))
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# Redis
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
