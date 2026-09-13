# Crypto Price Telegram Bot

A Telegram bot that sends daily cryptocurrency prices for BTC, ETH, and SOL. Users can subscribe to daily alerts or fetch prices on demand.

## Features

- Daily price updates for BTC, ETH, SOL
- On-demand price checks
- Per-user subscription management

## Setup

### 1. Get a Bot Token

1. Open Telegram and search for [@BotFather](https://t.me/BotFather)
2. Send `/newbot` and follow the prompts
3. Choose a name and username for your bot
4. Copy the token BotFather provides

### 2. Install

bash
git clone <repo-url>
cd crypto-telegram-bot
pip install -r requirements.txt


### 3. Configure

Create a `.env` file in the project root:


BOT_TOKEN=your_token_here


### 4. Run

bash
python bot.py


## Commands

| Command | Description |
|---|---|
| `/start` | Welcome message and overview |
| `/price` | Get current BTC, ETH, SOL prices |
| `/subscribe` | Enable daily price alerts |
| `/unsubscribe` | Disable daily alerts |
| `/help` | Show available commands |