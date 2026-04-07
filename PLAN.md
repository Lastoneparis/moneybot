# MoneyBot — Full Product Plan

## Hackathon: GOSIM Agentic Hackathon, Station F, Paris — Mai 2026

---

## 1. Pitch (10 secondes)

**MoneyBot** = un agent AI autonome qui tourne 24/7 sur ton ordi et fait de l'argent pour toi.
Il scanne le web, trouve des opportunités (freelance, crypto, contenu, arbitrage), exécute, et te rapporte.
Tu paies €5.99/mois. Le bot fait le reste.

---

## 2. Business Model

```
User installs MoneyBot
    │
    ├── Pays €5.99/month subscription → Creator (Stripe recurring)
    │
    ├── Bot runs 24/7 on user's machine
    │   ├── Scans internet for opportunities
    │   ├── Generates content, proposals, trades
    │   └── Revenue goes to user's Stripe/Crypto wallet
    │
    └── Optional: User gives a "trading budget" (secured card)
        └── Bot uses budget for investments/arbitrage
```

---

## 3. Architecture v2

```
┌─────────────────────────────────────────────────────────────┐
│  SETUP WIZARD (first run)                                    │
│  → Choose LLM (Claude Code / Local Ollama / API key)         │
│  → Connect Stripe or Crypto wallet                           │
│  → Pay €5.99/month subscription                              │
│  → Optional: trading budget + secured card                   │
│  → Optional: Telegram reporting channel                      │
└──────────────┬──────────────────────────────────────────────┘
               ▼
┌─────────────────────────────────────────────────────────────┐
│  SMART LLM ENGINE                                            │
│  ┌──────────┐  ┌───────────┐  ┌──────────┐  ┌────────────┐ │
│  │Claude Code│→ │Local Ollama│→ │Claude API│→ │Other APIs  │ │
│  │(primary)  │  │(fallback)  │  │(fallback) │  │(GLM/Kimi) │ │
│  └──────────┘  └───────────┘  └──────────┘  └────────────┘ │
│  Auto-switches when rate limit / error detected              │
└──────────────┬──────────────────────────────────────────────┘
               ▼
┌─────────────────────────────────────────────────────────────┐
│  OPPORTUNITY SCANNER (every 60s)                             │
│  ├── Freelance: Upwork, Remotive, Fiverr                     │
│  ├── Crypto: CoinGecko, DeFiLlama, DEX prices               │
│  ├── Content: HackerNews, Reddit, ProductHunt                │
│  ├── Arbitrage: Cross-platform price differences             │
│  └── Products: Market gaps → auto-create Stripe products     │
└──────────────┬──────────────────────────────────────────────┘
               ▼
┌─────────────────────────────────────────────────────────────┐
│  EXECUTION ENGINE                                            │
│  ├── ContentAgent: articles, threads, prompt packs           │
│  ├── FreelanceAgent: proposals, auto-apply                   │
│  ├── CryptoAgent: signals, DeFi yields, trade execution      │
│  ├── ProductAgent: create + sell digital products            │
│  └── AccountantAgent: revenue tracking, reporting            │
└──────────────┬──────────────────────────────────────────────┘
               ▼
┌─────────────────────────────────────────────────────────────┐
│  OUTPUT LAYER                                                │
│  ├── Streamlit GUI (live dashboard, always visible)          │
│  ├── Telegram reports (optional, configurable)               │
│  ├── Revenue → Stripe or Crypto wallet                       │
│  └── SQLite DB (all history, opportunities, revenue)         │
└─────────────────────────────────────────────────────────────┘
```

---

## 4. Setup Wizard Flow

```
Step 1: Welcome
  "Welcome to MoneyBot! Let's set you up in 2 minutes."

Step 2: Subscription (€5.99/month)
  → Stripe Checkout → recurring billing to creator
  → License key generated → stored locally

Step 3: Choose AI Engine
  □ Claude Code (recommended — already on your machine)
  □ Local model via Ollama (free, offline, install if needed)
  □ Anthropic API key (pay-per-use)
  □ OpenAI API key
  □ Other (GLM-4, Kimi, MiniMax)

Step 4: Revenue Destination
  □ Stripe Connect (bank account)
  □ Crypto wallet (ETH/USDC address)
  □ Both

Step 5: Trading Budget (optional)
  "Give the bot a budget to invest/trade with"
  → Card number (encrypted with Fernet, stored locally only)
  → Max budget: €___
  → Risk level: Conservative / Moderate / Aggressive

Step 6: Telegram Reports (optional)
  → Bot token
  → Chat ID
  → Report frequency: hourly / daily / on-revenue

Step 7: Skills Profile
  → What are you good at? (for freelance matching)
  → Interests (for content niche selection)

Step 8: Launch!
  → Bot starts scanning immediately
  → Dashboard opens in browser
```

---

## 5. LLM Fallback Chain

```
Claude Code CLI (primary, free with subscription)
    │ rate limit or error?
    ▼
Ollama local (llama3.1/mistral/phi3, free, offline)
    │ not installed or too slow?
    ▼
Anthropic API (if key provided)
    │ no key?
    ▼
OpenAI API (if key provided)
    │ no key?
    ▼
Built-in templates (zero LLM, rule-based fallback)
```

---

## 6. Security — Card Storage

```
User enters card number
    │
    ├── Encrypted with Fernet (AES-128-CBC)
    ├── Key derived from machine ID + user password
    ├── Stored in ~/.moneybot/vault.enc (local only)
    ├── NEVER transmitted anywhere
    ├── Max budget enforced (user sets limit)
    └── Every transaction logged + user can pause/stop
```

---

## 7. Subscription Model

- **Price**: €5.99/month
- **Payment**: Stripe Checkout (recurring)
- **License**: Generated after payment, stored locally
- **Validation**: Checked on startup (offline grace period: 7 days)
- **Trial**: 7 days free (no card required)

---

## 8. Revenue Streams for Creator

1. €5.99/month per user (subscription)
2. Optional premium features (advanced crypto, more scanners)
3. Marketplace for "skill packs" (future)

---

## 9. Build Phases

### Phase 1: Core (DONE)
- [x] Project structure, DB, config
- [x] Agent architecture (orchestrator + 4 agents)
- [x] Opportunity scanner (crypto, freelance, content, DeFi)
- [x] Stripe product creation (real payment links)
- [x] Claude Code integration
- [x] Streamlit dashboard
- [x] Autonomous loop

### Phase 2: Product Ready (NOW)
- [ ] Setup wizard (CLI interactive)
- [ ] Smart LLM engine (Claude Code → Ollama → API fallback)
- [ ] Subscription system (Stripe recurring €5.99)
- [ ] Telegram reporting
- [ ] Secure card vault
- [ ] Config file (~/.moneybot/config.json)

### Phase 3: Polish
- [ ] One-line installer (curl | bash)
- [ ] Streamlit GUI improvements (real-time, dark theme)
- [ ] More scanners (Fiverr API, crypto DEX, job boards)
- [ ] Crypto wallet integration (send USDC)
- [ ] Error handling, retry, resilience

### Phase 4: Hackathon Demo
- [ ] MoFA framework integration
- [ ] Hackathon LLM models (GLM-4, Kimi)
- [ ] Pitch deck
- [ ] Live demo (real revenue generation)

---

## 10. File Structure (Final)

```
moneybot/
├── setup.py              ← Setup wizard (first run)
├── autonomous.py         ← Main autonomous loop
├── create_stripe_products.py
├── agents/
│   ├── orchestrator.py
│   ├── llm_engine.py     ← Smart multi-LLM with fallback
│   ├── opportunity_scanner.py
│   ├── planner.py
│   ├── executor.py
│   ├── marketer.py
│   └── accountant.py
├── tools/
│   ├── browser.py
│   ├── stripe_tool.py
│   ├── telegram_reporter.py  ← Telegram reports
│   ├── crypto_wallet.py
│   ├── card_vault.py     ← Encrypted card storage
│   └── subscription.py   ← License validation
├── frontend/
│   ├── dashboard.py      ← Streamlit GUI
│   └── telegram_bot.py
├── config/
│   ├── settings.py
│   └── database.py
├── output/               ← Generated content, proposals
├── data/                 ← SQLite DB, ChromaDB
├── PLAN.md
├── TRACKER.md
└── README.md
```
