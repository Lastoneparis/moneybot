"""MoneyBot — Live Command Center Dashboard.

Shows everything the bot is doing in real-time:
- What it's scanning, creating, executing
- Revenue (Stripe + Crypto)
- Wallet balances
- Live agent feed
- Opportunity pipeline
- Content created
- Full control panel
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import sqlite3, json, time
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
from datetime import datetime
from pathlib import Path
from config.settings import DATABASE_PATH

st.set_page_config(page_title="MoneyBot HQ", page_icon="🤖", layout="wide", initial_sidebar_state="collapsed")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;700&family=Inter:wght@400;600;800&display=swap');
.stApp { background: linear-gradient(135deg, #0a0a0a 0%, #1a0a2e 50%, #0a0a0a 100%); color: #e0e0e0; }
.main-title { font-family: 'Inter'; font-size: 2.8rem; font-weight: 800;
    background: linear-gradient(90deg, #00ff88, #00d4ff, #a855f7);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    text-align: center; padding: 0.5rem 0; letter-spacing: -0.02em; }
.subtitle { text-align: center; color: #666; font-size: 0.95rem; margin-bottom: 1.5rem; }
.glow-green { font-family: 'JetBrains Mono'; font-size: 2.8rem; font-weight: 700; color: #00ff88;
    text-shadow: 0 0 20px rgba(0,255,136,0.3); text-align: center; }
.glow-blue { font-family: 'JetBrains Mono'; font-size: 2.8rem; font-weight: 700; color: #00d4ff;
    text-shadow: 0 0 20px rgba(0,212,255,0.3); text-align: center; }
.glow-purple { font-family: 'JetBrains Mono'; font-size: 2.8rem; font-weight: 700; color: #a855f7;
    text-shadow: 0 0 20px rgba(168,85,247,0.3); text-align: center; }
.glow-gold { font-family: 'JetBrains Mono'; font-size: 2.8rem; font-weight: 700; color: #fbbf24;
    text-shadow: 0 0 20px rgba(251,191,36,0.3); text-align: center; }
.metric-label { color: #888; font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.15em;
    text-align: center; margin-top: 0.3rem; }
.card { background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.08);
    border-radius: 14px; padding: 1.2rem; margin: 0.3rem 0; }
.feed-item { background: rgba(255,255,255,0.02); border-left: 3px solid #00ff88;
    border-radius: 0 8px 8px 0; padding: 0.6rem 1rem; margin: 0.3rem 0;
    font-family: 'JetBrains Mono'; font-size: 0.78rem; }
.feed-crypto { border-left-color: #fbbf24; }
.feed-content { border-left-color: #a855f7; }
.feed-proposal { border-left-color: #00d4ff; }
.feed-defi { border-left-color: #4ecdc4; }
.section-title { font-family: 'Inter'; font-size: 1.15rem; font-weight: 600; color: #fff;
    margin: 1.2rem 0 0.6rem 0; border-bottom: 1px solid rgba(255,255,255,0.1); padding-bottom: 0.4rem; }
.wallet-box { background: linear-gradient(135deg, rgba(0,255,136,0.05), rgba(168,85,247,0.05));
    border: 1px solid rgba(0,255,136,0.2); border-radius: 12px; padding: 1rem;
    font-family: 'JetBrains Mono'; font-size: 0.85rem; }
.pulse { animation: pulse 2s ease-in-out infinite; }
@keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: 0.5; } }
#MainMenu {visibility: hidden;} footer {visibility: hidden;} .stDeployButton {display: none;}
</style>
""", unsafe_allow_html=True)


def db():
    try:
        d = sqlite3.connect(DATABASE_PATH)
        d.row_factory = sqlite3.Row
        return d
    except: return None

def q(d, sql, p=()):
    try: return d.execute(sql, p).fetchall()
    except: return []

def q1(d, sql, p=()):
    try: return d.execute(sql, p).fetchone()
    except: return None


def main():
    d = db()
    if not d:
        st.error("Start MoneyBot first: `python autonomous.py`")
        return

    # ─── Header ────────────────────────────────────────────────────
    st.markdown('<div class="main-title">MoneyBot HQ</div>', unsafe_allow_html=True)

    # Check if bot is alive + LLM status
    recent = q1(d, "SELECT created_at FROM agent_tasks ORDER BY created_at DESC LIMIT 1")

    # Read LLM status
    llm_status_file = Path(__file__).parent.parent / "data" / "llm_status.json"
    llm_info = {}
    if llm_status_file.exists():
        try:
            with open(llm_status_file) as f:
                llm_info = json.load(f)
        except: pass

    llm_provider = llm_info.get("current_provider", "unknown")
    llm_primary = llm_info.get("primary", "?")
    llm_calls = llm_info.get("call_count", 0)
    llm_stats = llm_info.get("provider_stats", {})
    llm_icons = {"claude_code": "🤖 Claude Code", "ollama": "🏠 Ollama Local", "anthropic": "🔑 Anthropic API",
                 "openai": "🔑 OpenAI API", "template": "📋 Template Fallback"}
    llm_display = llm_icons.get(llm_provider, f"❓ {llm_provider}")

    if recent:
        st.markdown(f'<div class="subtitle"><span class="pulse">🟢</span> Agent LIVE — '
                    f'Brain: <b>{llm_display}</b> ({llm_calls} calls) — scanning 24/7</div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="subtitle">🔴 Agent offline — run <code>python autonomous.py</code></div>', unsafe_allow_html=True)

    # ─── Top Metrics ───────────────────────────────────────────────
    rev = (q1(d, "SELECT COALESCE(SUM(amount),0) as v FROM transactions") or {"v": 0})["v"]
    actions = (q1(d, "SELECT COUNT(*) as v FROM agent_tasks WHERE agent_type='autonomous'") or {"v": 0})["v"]
    content = (q1(d, "SELECT COUNT(*) as v FROM content") or {"v": 0})["v"]
    proposals = (q1(d, "SELECT COUNT(*) as v FROM agent_tasks WHERE action='proposal_generated'") or {"v": 0})["v"]
    signals = (q1(d, "SELECT COUNT(*) as v FROM agent_tasks WHERE action IN ('trade_signal','yield_found')") or {"v": 0})["v"]
    opps = (q1(d, "SELECT COUNT(*) as v FROM agent_tasks WHERE agent_type='scanner'") or {"v": 0})["v"]

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    with c1:
        st.markdown(f'<div class="card"><div class="glow-green">€{rev:.2f}</div><div class="metric-label">Revenue</div></div>', unsafe_allow_html=True)
    with c2:
        st.markdown(f'<div class="card"><div class="glow-blue">{actions}</div><div class="metric-label">Actions Done</div></div>', unsafe_allow_html=True)
    with c3:
        st.markdown(f'<div class="card"><div class="glow-purple">{content}</div><div class="metric-label">Content Made</div></div>', unsafe_allow_html=True)
    with c4:
        st.markdown(f'<div class="card"><div class="glow-gold">{proposals}</div><div class="metric-label">Proposals</div></div>', unsafe_allow_html=True)
    with c5:
        st.markdown(f'<div class="card"><div class="glow-blue">{signals}</div><div class="metric-label">Crypto Signals</div></div>', unsafe_allow_html=True)
    with c6:
        st.markdown(f'<div class="card"><div class="glow-green">{opps}</div><div class="metric-label">Opportunities</div></div>', unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # ─── Two columns: Live Feed + Stats ────────────────────────────
    col_feed, col_stats = st.columns([3, 2])

    with col_feed:
        st.markdown('<div class="section-title">🔴 Live Agent Feed — What MoneyBot is doing RIGHT NOW</div>', unsafe_allow_html=True)

        feed = q(d, """
            SELECT agent_type, action, input_data, output_data, status, created_at
            FROM agent_tasks
            ORDER BY created_at DESC LIMIT 25
        """)

        if feed:
            for item in feed:
                action = item["action"]
                try:
                    inp = json.loads(item["input_data"] or "{}")
                except: inp = {}
                try:
                    out = json.loads(item["output_data"] or "{}")
                except: out = {}

                # Convert UTC from DB to local time
                raw_ts = item["created_at"] or ""
                try:
                    from datetime import timezone
                    utc_dt = datetime.strptime(raw_ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
                    local_dt = utc_dt.astimezone()
                    ts = local_dt.strftime("%H:%M:%S")
                except Exception:
                    ts = raw_ts[-8:] if raw_ts else ""
                title = inp.get("title", inp.get("message", action))[:70]
                source = inp.get("source", out.get("source", ""))

                # Color-code by type
                css_class = "feed-item"
                icon = "🤖"
                detail = ""

                if action == "proposal_generated":
                    css_class = "feed-item feed-proposal"
                    icon = "📝"
                    value = out.get("value", "?")
                    detail = f" — Est. €{value}"
                elif action == "content_created":
                    css_class = "feed-item feed-content"
                    icon = "📄"
                    detail = f" — {source}"
                elif action == "trade_signal":
                    css_class = "feed-item feed-crypto"
                    icon = "📊"
                    change = out.get("change", 0)
                    if change:
                        detail = f" — {change:+.1f}%"
                elif action == "yield_found":
                    css_class = "feed-item feed-defi"
                    icon = "🌾"
                    apy = out.get("apy", 0)
                    chain = out.get("chain", "")
                    detail = f" — {apy:.1f}% APY on {chain}"
                elif action == "analyzed":
                    icon = "🔬"
                elif "scan" in action.lower():
                    icon = "🔍"
                elif item["agent_type"] == "log":
                    msg = inp.get("message", "")
                    icon = ""
                    title = msg
                    css_class = "feed-item"

                st.markdown(f'<div class="{css_class}">{icon} <b>{ts}</b> {title}{detail}</div>', unsafe_allow_html=True)
        else:
            st.info("Waiting for agent activity...")

    with col_stats:
        # Wallet
        st.markdown('<div class="section-title">💎 Crypto Wallet</div>', unsafe_allow_html=True)
        wallet_file = Path.home() / ".moneybot" / "wallet.enc"
        if wallet_file.exists():
            with open(wallet_file) as f:
                wdata = json.load(f)
            addr = wdata.get("address", "?")
            st.markdown(f"""<div class="wallet-box">
                <b>Address:</b> {addr[:10]}...{addr[-6:]}<br>
                <b>Networks:</b> {', '.join(wdata.get('networks', {}).keys())}<br>
                <b>Deposit:</b> Send ETH/USDC to this address<br>
                <a href="https://etherscan.io/address/{addr}" target="_blank" style="color:#00ff88">View on Etherscan →</a>
            </div>""", unsafe_allow_html=True)
        else:
            st.info("Wallet will be created on first run")

        # LLM Engine Status
        st.markdown('<div class="section-title">🧠 AI Brain Status</div>', unsafe_allow_html=True)
        if llm_info:
            provider_colors = {"claude_code": "#00ff88", "ollama": "#fbbf24", "anthropic": "#a855f7", "openai": "#00d4ff"}
            active_color = provider_colors.get(llm_provider, "#888")
            stats_html = ""
            for prov, count in llm_stats.items():
                pname = llm_icons.get(prov, prov)
                is_active = "◆" if prov == llm_provider else "◇"
                stats_html += f"{is_active} {pname}: {count} calls<br>"
            failures = llm_info.get("claude_failures", 0)
            fail_warn = f"<br>⚠️ Claude failures: {failures}/3" if failures > 0 else ""
            st.markdown(f"""<div class="wallet-box" style="border-color:{active_color}">
                <b>Active:</b> <span style="color:{active_color}">{llm_display}</span><br>
                <b>Primary:</b> {llm_icons.get(llm_primary, llm_primary)}<br>
                <b>Total calls:</b> {llm_calls}<br><br>
                {stats_html}{fail_warn}
            </div>""", unsafe_allow_html=True)
        else:
            st.info("LLM status will appear when bot starts")

        # Stripe Products
        st.markdown('<div class="section-title">💳 Stripe Products</div>', unsafe_allow_html=True)
        links_file = Path(__file__).parent.parent / "output" / "payment_links.txt"
        if links_file.exists():
            for line in links_file.read_text().strip().split("\n"):
                if "|" in line:
                    parts = line.split("|")
                    name = parts[0].strip()
                    price = parts[1].strip() if len(parts) > 1 else ""
                    link = parts[2].strip() if len(parts) > 2 else ""
                    st.markdown(f'<div class="card">💰 <b>{name}</b><br>{price} — <a href="{link}" style="color:#00ff88" target="_blank">Payment Link</a></div>', unsafe_allow_html=True)
        else:
            st.info("No products yet")

        # Actions breakdown
        st.markdown('<div class="section-title">📊 Actions Breakdown</div>', unsafe_allow_html=True)
        breakdown = q(d, """
            SELECT action, COUNT(*) as count
            FROM agent_tasks WHERE agent_type = 'autonomous'
            GROUP BY action ORDER BY count DESC
        """)
        if breakdown:
            df = pd.DataFrame([dict(b) for b in breakdown])
            fig = px.bar(df, x="action", y="count",
                color_discrete_sequence=["#00ff88"])
            fig.update_layout(
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                font_color="#e0e0e0", margin=dict(t=10,b=30,l=30,r=10), height=200,
                xaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
                yaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
                showlegend=False,
            )
            st.plotly_chart(fig, use_container_width=True)

    # ─── Published Content (LIVE on the internet) ──────────────────
    st.markdown("<br>", unsafe_allow_html=True)
    published = q(d, """
        SELECT input_data, output_data, created_at FROM agent_tasks
        WHERE agent_type = 'distributor' AND action = 'published'
        ORDER BY created_at DESC LIMIT 20
    """)
    if published:
        st.markdown('<div class="section-title">🌍 LIVE on the Internet — Content Making Money</div>', unsafe_allow_html=True)
        for pub in published:
            try:
                inp = json.loads(pub["input_data"] or "{}")
                out = json.loads(pub["output_data"] or "{}")
            except: continue
            platform = inp.get("platform", "?")
            title = inp.get("title", "?")[:60]
            url = out.get("url", "")
            raw_ts = pub["created_at"] or ""
            try:
                from datetime import timezone
                utc_dt = datetime.strptime(raw_ts, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
                ts = utc_dt.astimezone().strftime("%H:%M")
            except: ts = raw_ts[-8:]
            plat_icons = {"telegraph": "📡", "github_gist": "🐙", "devto": "📝", "medium": "📰"}
            icon = plat_icons.get(platform, "🌐")
            st.markdown(f'<div class="feed-item" style="border-left-color:#ff6b6b">'
                       f'{icon} <b>{ts}</b> [{platform}] <a href="{url}" target="_blank" style="color:#00ff88">{title}</a></div>',
                       unsafe_allow_html=True)

    # ─── Bottom: Content Pipeline + Recent Output ──────────────────
    st.markdown("<br>", unsafe_allow_html=True)
    col_content, col_output = st.columns(2)

    with col_content:
        st.markdown('<div class="section-title">📝 Content Pipeline</div>', unsafe_allow_html=True)
        items = q(d, "SELECT content_type, title, platform, status, created_at FROM content ORDER BY created_at DESC LIMIT 10")
        if items:
            for c in items:
                icons = {"article": "📄", "thread": "🐦", "prompt_pack": "🎯", "product": "🏭"}
                icon = icons.get(c["content_type"], "📝")
                st.markdown(f'<div class="card">{icon} <b>{(c["title"] or "?")[:50]}</b><br>'
                           f'<span style="color:#888">{c["content_type"]} · {c["platform"] or "?"} · {c["status"]}</span></div>',
                           unsafe_allow_html=True)
        else:
            st.info("No content yet")

    with col_output:
        st.markdown('<div class="section-title">📁 Generated Files</div>', unsafe_allow_html=True)
        output_dir = Path(__file__).parent.parent / "output"
        if output_dir.exists():
            files = sorted(output_dir.glob("*.md"), key=lambda f: f.stat().st_mtime, reverse=True)[:10]
            for f in files:
                size = f.stat().st_size
                icon = "📝" if "proposal" in f.name else "📄" if "article" in f.name else "🏭" if "product" in f.name else "📦"
                st.markdown(f'<div class="card">{icon} <b>{f.name}</b> <span style="color:#888">({size:,} bytes)</span></div>',
                           unsafe_allow_html=True)
        else:
            st.info("No output files yet")

    # ─── Bot capabilities ──────────────────────────────────────────
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<div class="section-title">🧠 MoneyBot Capabilities (Active)</div>', unsafe_allow_html=True)

    cap_cols = st.columns(4)
    capabilities = [
        ("💼 Freelance", "Scans Upwork, Remotive.\nAuto-generates proposals.\nMatches by skills."),
        ("📄 Content", "SEO articles from trends.\nTwitter threads.\nAffiliate links."),
        ("📊 Crypto", "Price signals (CoinGecko).\nDeFi yields (DeFiLlama).\nArbitrage detection."),
        ("🏭 Products", "Prompt packs.\nEbooks, guides.\nStripe payment links."),
    ]
    for col, (title, desc) in zip(cap_cols, capabilities):
        with col:
            st.markdown(f'<div class="card"><b>{title}</b><br><span style="color:#aaa;font-size:0.8rem">{desc}</span></div>', unsafe_allow_html=True)

    d.close()

    # Footer
    st.markdown(f"""<div style="text-align:center;color:#444;font-size:0.75rem;padding:2rem 0">
        MoneyBot v3.0 — Autonomous Revenue Agent<br>
        Refreshes every 5s · {datetime.now().strftime('%H:%M:%S')}
    </div>""", unsafe_allow_html=True)

    time.sleep(5)
    st.rerun()


if __name__ == "__main__":
    main()
