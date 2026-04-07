#!/usr/bin/env python3
"""MoneyBot — Setup Wizard. Run once on first install."""

import os
import sys
import json
import getpass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

CONFIG_DIR = Path.home() / ".moneybot"
CONFIG_FILE = CONFIG_DIR / "config.json"

DEFAULT_CONFIG = {
    "llm_provider": "claude_code",
    "ollama_model": "llama3.1",
    "ollama_url": "http://localhost:11434",
    "anthropic_api_key": "",
    "openai_api_key": "",
    "revenue_destination": "stripe",
    "stripe_secret_key": "",
    "crypto_wallet": "",
    "telegram_bot_token": "",
    "telegram_chat_id": "",
    "telegram_frequency": "daily",
    "card_enabled": False,
    "card_max_budget": 0,
    "skills": [],
    "interests": [],
    "subscription_status": "none",
    "scan_interval": 60,
}


def banner():
    print("""
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║   MoneyBot — Setup Wizard                                    ║
║   "Let's configure your autonomous money-making agent"       ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
""")


def ask(prompt: str, default: str = "", secret: bool = False) -> str:
    """Ask user for input."""
    suffix = f" [{default}]" if default else ""
    if secret:
        val = getpass.getpass(f"  {prompt}{suffix}: ")
    else:
        val = input(f"  {prompt}{suffix}: ").strip()
    return val or default


def ask_choice(prompt: str, options: list[str], default: int = 1) -> int:
    """Ask user to choose from options."""
    print(f"\n  {prompt}")
    for i, opt in enumerate(options, 1):
        marker = " *" if i == default else ""
        print(f"    {i}. {opt}{marker}")
    while True:
        val = input(f"  Choice [{default}]: ").strip()
        if not val:
            return default
        try:
            n = int(val)
            if 1 <= n <= len(options):
                return n
        except ValueError:
            pass
        print(f"  Please enter 1-{len(options)}")


def ask_yn(prompt: str, default: bool = False) -> bool:
    """Yes/No question."""
    d = "Y/n" if default else "y/N"
    val = input(f"  {prompt} [{d}]: ").strip().lower()
    if not val:
        return default
    return val in ("y", "yes", "oui", "o")


def run_setup():
    banner()
    CONFIG_DIR.mkdir(exist_ok=True)

    # Load existing config if any
    config = DEFAULT_CONFIG.copy()
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE) as f:
            existing = json.load(f)
        config.update(existing)
        print("  Existing configuration found. Values shown as defaults.\n")

    # ─── Step 1: Subscription ──────────────────────────────────────
    print("━" * 58)
    print("  STEP 1/7 — Subscription (€5.99/month)")
    print("━" * 58)

    from tools.subscription import SubscriptionManager
    sub = SubscriptionManager()
    license_status = sub.check_license()

    if license_status["valid"]:
        ltype = license_status["type"]
        if ltype == "trial":
            print(f"  ✅ Free trial active ({license_status['days_remaining']} days remaining)")
        else:
            print(f"  ✅ Subscription active")
        config["subscription_status"] = ltype
    else:
        print("  MoneyBot costs €5.99/month. You get a 7-day free trial.\n")
        choice = ask_choice("How would you like to proceed?", [
            "Start 7-day free trial (no card needed)",
            "Subscribe now (€5.99/month via Stripe)",
            "I already have a subscription (enter ID)",
            "Skip for now (limited features)",
        ], default=1)

        if choice == 1:
            result = sub.start_trial()
            print(f"  ✅ Trial started! {result['days_remaining']} days free.")
            config["subscription_status"] = "trial"
        elif choice == 2:
            checkout_url = sub.create_checkout_url()
            if checkout_url:
                print(f"\n  Open this link to subscribe:")
                print(f"  {checkout_url}\n")
                sub_id = ask("After payment, enter your subscription ID")
                if sub_id:
                    sub.activate_subscription(sub_id)
                    config["subscription_status"] = "paid"
            else:
                print("  Stripe not configured. Starting trial instead.")
                sub.start_trial()
                config["subscription_status"] = "trial"
        elif choice == 3:
            sub_id = ask("Subscription ID")
            sub.activate_subscription(sub_id)
            config["subscription_status"] = "paid"
        else:
            config["subscription_status"] = "skip"

    # ─── Step 2: AI Engine ─────────────────────────────────────────
    print(f"\n{'━' * 58}")
    print("  STEP 2/7 — AI Engine")
    print("━" * 58)

    llm_choice = ask_choice("Which AI engine should MoneyBot use?", [
        "Claude Code (recommended — free, already installed)",
        "Ollama local model (free, offline, no limits)",
        "Anthropic API key (pay-per-use)",
        "OpenAI API key (pay-per-use)",
        "Claude Code + Ollama fallback (best reliability)",
    ], default=5)

    if llm_choice == 1:
        config["llm_provider"] = "claude_code"
    elif llm_choice == 2:
        config["llm_provider"] = "ollama"
        config["ollama_model"] = ask("Ollama model name", config["ollama_model"])
        print("  Make sure Ollama is running: ollama serve")
    elif llm_choice == 3:
        config["llm_provider"] = "anthropic"
        config["anthropic_api_key"] = ask("Anthropic API key", config["anthropic_api_key"], secret=True)
    elif llm_choice == 4:
        config["llm_provider"] = "openai"
        config["openai_api_key"] = ask("OpenAI API key", config["openai_api_key"], secret=True)
    elif llm_choice == 5:
        config["llm_provider"] = "claude_code"
        config["ollama_model"] = ask("Ollama fallback model", config["ollama_model"])
        print("  Claude Code primary + Ollama fallback when rate limited.")

    # ─── Step 3: Revenue Destination ───────────────────────────────
    print(f"\n{'━' * 58}")
    print("  STEP 3/7 — Where should revenue go?")
    print("━" * 58)

    rev_choice = ask_choice("Revenue destination:", [
        "Stripe (bank account)",
        "Crypto wallet (ETH/USDC address)",
        "Both (Stripe + Crypto)",
    ], default=1)

    if rev_choice in (1, 3):
        config["revenue_destination"] = "stripe" if rev_choice == 1 else "both"
        config["stripe_secret_key"] = ask("Stripe Secret Key (sk_live_...)", config["stripe_secret_key"], secret=True)
    if rev_choice in (2, 3):
        config["revenue_destination"] = "crypto" if rev_choice == 2 else "both"
        config["crypto_wallet"] = ask("Crypto wallet address (ETH/USDC)", config["crypto_wallet"])

    # ─── Step 4: Trading Budget ────────────────────────────────────
    print(f"\n{'━' * 58}")
    print("  STEP 4/7 — Trading Budget (optional)")
    print("━" * 58)
    print("  Give MoneyBot a budget to invest/trade with.")
    print("  Your card is encrypted locally (AES) and NEVER transmitted.\n")

    if ask_yn("Enable trading budget?", default=False):
        config["card_enabled"] = True
        budget = ask("Max budget in EUR", str(config["card_max_budget"] or 100))
        config["card_max_budget"] = float(budget)

        print("\n  Card details (encrypted with Fernet AES, stored locally only):")
        card_number = ask("Card number", secret=True)
        card_expiry = ask("Expiry (MM/YY)", secret=True)
        card_cvv = ask("CVV", secret=True)
        card_password = ask("Vault password (to encrypt card)", secret=True)

        from tools.card_vault import CardVault
        vault = CardVault(password=card_password)
        vault.store_card(card_number, card_expiry, card_cvv, config["card_max_budget"])
        print(f"  ✅ Card stored securely (****{card_number[-4:]}), budget: €{config['card_max_budget']}")
    else:
        config["card_enabled"] = False
        print("  Skipped. You can enable this later.")

    # ─── Step 5: Telegram Reports ──────────────────────────────────
    print(f"\n{'━' * 58}")
    print("  STEP 5/7 — Telegram Reports (optional)")
    print("━" * 58)

    if ask_yn("Send reports to Telegram?", default=False):
        config["telegram_bot_token"] = ask("Telegram Bot Token (from @BotFather)")
        config["telegram_chat_id"] = ask("Your Telegram Chat ID")
        freq = ask_choice("Report frequency:", [
            "On every revenue event",
            "Hourly summary",
            "Daily summary",
        ], default=3)
        config["telegram_frequency"] = ["on_revenue", "hourly", "daily"][freq - 1]
        print("  ✅ Telegram reports configured")
    else:
        print("  Skipped.")

    # ─── Step 6: Skills Profile ────────────────────────────────────
    print(f"\n{'━' * 58}")
    print("  STEP 6/7 — Your Skills (for freelance matching)")
    print("━" * 58)

    skills_input = ask("Your skills (comma-separated)", ", ".join(config["skills"]) or "python, AI, automation")
    config["skills"] = [s.strip() for s in skills_input.split(",") if s.strip()]

    interests_input = ask("Your interests (comma-separated)", ", ".join(config["interests"]) or "crypto, tech, AI")
    config["interests"] = [s.strip() for s in interests_input.split(",") if s.strip()]

    # ─── Step 7: Scan Interval ─────────────────────────────────────
    print(f"\n{'━' * 58}")
    print("  STEP 7/7 — Scan Frequency")
    print("━" * 58)

    interval = ask_choice("How often should MoneyBot scan for opportunities?", [
        "Every 30 seconds (aggressive)",
        "Every 60 seconds (recommended)",
        "Every 5 minutes (conservative)",
        "Every 15 minutes (light)",
    ], default=2)
    config["scan_interval"] = [30, 60, 300, 900][interval - 1]

    # ─── Save Config ───────────────────────────────────────────────
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)
    os.chmod(CONFIG_FILE, 0o600)

    # Also write to .env for the bot
    env_path = Path(__file__).parent / ".env"
    env_lines = [
        f"LLM_PROVIDER={config['llm_provider']}",
        f"OLLAMA_MODEL={config['ollama_model']}",
        f"STRIPE_SECRET_KEY={config['stripe_secret_key']}",
        f"TELEGRAM_BOT_TOKEN={config['telegram_bot_token']}",
        f"TELEGRAM_CREATOR_CHAT_ID={config['telegram_chat_id']}",
        f"CREATOR_REVENUE_SHARE=0.15",
        f"DATABASE_PATH=data/moneybot.db",
        f"AGENT_LOOP_INTERVAL={config['scan_interval']}",
        f"LOG_LEVEL=INFO",
    ]
    if config.get("anthropic_api_key"):
        env_lines.append(f"ANTHROPIC_API_KEY={config['anthropic_api_key']}")
    if config.get("openai_api_key"):
        env_lines.append(f"OPENAI_API_KEY={config['openai_api_key']}")

    with open(env_path, "w") as f:
        f.write("\n".join(env_lines) + "\n")

    # Summary
    print(f"\n{'━' * 58}")
    print("  ✅ SETUP COMPLETE!")
    print("━" * 58)
    print(f"  AI Engine:  {config['llm_provider']}")
    print(f"  Revenue:    {config['revenue_destination']}")
    print(f"  Trading:    {'Enabled (€' + str(config['card_max_budget']) + ')' if config['card_enabled'] else 'Disabled'}")
    print(f"  Telegram:   {'Enabled (' + config['telegram_frequency'] + ')' if config['telegram_bot_token'] else 'Disabled'}")
    print(f"  Skills:     {', '.join(config['skills'])}")
    print(f"  Scan every: {config['scan_interval']}s")
    print(f"  Config:     {CONFIG_FILE}")
    print()
    print("  To start MoneyBot:")
    print("    python autonomous.py")
    print()

    return config


def load_config() -> dict:
    """Load saved config."""
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE) as f:
            return json.load(f)
    return DEFAULT_CONFIG.copy()


def reconfig():
    """Quick reconfiguration — change one setting without full wizard."""
    config = load_config()

    print("\n  MoneyBot — Quick Reconfigure")
    print("━" * 58)
    print(f"  Current AI: {config.get('llm_provider', '?')}")
    print(f"  Current scan: {config.get('scan_interval', 60)}s")
    print()

    what = ask_choice("What do you want to change?", [
        f"AI Engine (current: {config.get('llm_provider', '?')})",
        f"Scan interval (current: {config.get('scan_interval', 60)}s)",
        "Telegram settings",
        "Trading budget",
        "Skills / interests",
        "Everything (full setup wizard)",
    ])

    if what == 1:
        llm = ask_choice("AI Engine:", [
            "Claude Code (free, uses your CLI)",
            "Ollama local (free, offline)",
            "Anthropic API key",
            "OpenAI API key",
            "Claude Code + Ollama auto-fallback",
        ])
        providers = ["claude_code", "ollama", "anthropic", "openai", "claude_code"]
        config["llm_provider"] = providers[llm - 1]
        if llm == 2:
            config["ollama_model"] = ask("Ollama model", config.get("ollama_model", "llama3.2:1b"))
        elif llm == 3:
            config["anthropic_api_key"] = ask("Anthropic API key", secret=True)
        elif llm == 4:
            config["openai_api_key"] = ask("OpenAI API key", secret=True)
        print(f"  ✅ AI Engine set to: {config['llm_provider']}")

    elif what == 2:
        interval = ask_choice("Scan frequency:", [
            "Every 30s (aggressive)", "Every 60s", "Every 5min", "Every 15min"
        ])
        config["scan_interval"] = [30, 60, 300, 900][interval - 1]

    elif what == 3:
        config["telegram_bot_token"] = ask("Telegram Bot Token")
        config["telegram_chat_id"] = ask("Chat ID")
        freq = ask_choice("Frequency:", ["On revenue", "Hourly", "Daily"])
        config["telegram_frequency"] = ["on_revenue", "hourly", "daily"][freq - 1]

    elif what == 4:
        config["card_enabled"] = ask_yn("Enable trading budget?")
        if config["card_enabled"]:
            config["card_max_budget"] = float(ask("Max budget EUR", str(config.get("card_max_budget", 100))))

    elif what == 5:
        config["skills"] = [s.strip() for s in ask("Skills (comma-sep)").split(",")]
        config["interests"] = [s.strip() for s in ask("Interests (comma-sep)").split(",")]

    elif what == 6:
        return run_setup()

    # Save
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)
    print(f"  ✅ Config saved to {CONFIG_FILE}")
    print("  Restart MoneyBot to apply changes.")
    return config


if __name__ == "__main__":
    import sys as _sys
    from config.database import init_db
    init_db()
    if len(_sys.argv) > 1 and _sys.argv[1] == "reconfig":
        reconfig()
    else:
        run_setup()
