#!/bin/bash
cd /Users/HUGOMORICEAU/moneybot
rm -f /tmp/brave_moneybot_session/Singleton* 2>/dev/null
while true; do
    echo "$(date) — MoneyBot Agent starting..."
    PYTHONUNBUFFERED=1 python agent.py 2>&1 | tee -a /tmp/moneybot.log
    echo "$(date) — Agent crashed, restarting in 5s..."
    rm -f /tmp/brave_moneybot_session/Singleton* 2>/dev/null
    sleep 5
done
