"""
AlphaAgents v2.0 — AI-Powered Equity Research Platform
Enterprise SaaS Streamlit Dashboard (LangGraph · yFinance · Tavily · NewsAPI · Gemini)
"""

import json
import logging
import os
import sys
import time
from datetime import datetime
from typing import Dict, Any, List

import altair as alt
import pandas as pd
import streamlit as st

# ── Path, logging & environment setup ──────────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")

from dotenv import load_dotenv

load_dotenv()

# Bridge Streamlit Community Cloud secrets into os.environ when present
try:
    for _key in (
        "GOOGLE_API_KEY",
        "TAVILY_API_KEY",
        "NEWS_API_KEY",
        "GROQ_API_KEY",
        "XAI_API_KEY",
        "XAI_BASE_URL",
        "GEMINI_MODEL",
        "DATABASE_URL",
    ):
        if _key in st.secrets and not os.getenv(_key):
            os.environ[_key] = str(st.secrets[_key])
except Exception:
    pass

from src.agents.orchestrator import resolve_ticker_with_meta
from src.agents.financial_data import format_financial_report
from src.agents.news_agent import evaluate_relevance_and_sentiment
from src.agents.bull_bear import run_bull_agent, run_bear_agent, run_synthesis_agent
from src.agents.writer import run_writer
from src.agents.critic import run_critic
from src.tools.yfinance_tool import fetch_financial_data, fetch_price_history
from src.tools.tavily_tool import search_web_with_meta
from src.tools.newsapi_tool import fetch_recent_news_with_meta
from src.utils.pdf_export import generate_memo_pdf
from src.utils.excel_export import generate_report_excel
from src.utils.qa_helper import answer_followup_question
from src.utils.quick_lookup import is_company_related, summarize_lookup_with_gemini
from src.utils.portfolio import analyze_portfolio
from src.utils.ui_theme import get_theme_css, get_theme_tokens, style_altair_chart
from src.utils.auth import (
    init_db,
    validate_session,
    logout_session,
    update_user_theme,
    update_user_profile,
    change_user_password,
    get_user_watchlist,
    add_user_watchlist,
    remove_user_watchlist,
    save_user_report,
    get_user_reports,
    delete_user_report,
)
from src.utils.auth_ui import render_auth_screen

# Optional horizontal menu package (graceful fallback if not installed)
try:
    from streamlit_option_menu import option_menu as _option_menu
    _HAS_OPTION_MENU = True
except Exception:
    _HAS_OPTION_MENU = False

# ── Page config (collapsed sidebar for top-nav SaaS layout) ────────────────────
st.set_page_config(
    page_title="AlphaAgents v2.0 — AI Equity Research",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

init_db()

# ── Authentication Gate ────────────────────────────────────────────────────────
if "theme" not in st.session_state:
    st.session_state.theme = "Dark"

_valid_user = validate_session(st.session_state.get("auth_token"))
if not _valid_user:
    st.session_state.user = None
    st.session_state.auth_token = None
    render_auth_screen()
    st.stop()

current_user = _valid_user
st.session_state.user = current_user
user_id = int(current_user["id"])

if not st.session_state.get("theme_synced_for"):
    st.session_state.theme = current_user.get("theme", "Dark")
    st.session_state.theme_synced_for = user_id

active_theme = st.session_state.theme
tokens = get_theme_tokens(active_theme)
st.markdown(get_theme_css(active_theme), unsafe_allow_html=True)

# Keep sidebar hidden cleanly in top-nav layout
st.markdown(
    """
    <style>
    section[data-testid="stSidebar"] { display: none !important; }
    [data-testid="collapsedControl"] { display: none !important; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ── Cached fetchers (TTL = 1 hour) ─────────────────────────────────────────────
@st.cache_data(ttl=3600, show_spinner=False)
def cached_fetch_financials(ticker: str) -> Dict[str, Any]:
    return fetch_financial_data(ticker)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_fetch_history(ticker: str, timeframe: str) -> Dict[str, Any]:
    return fetch_price_history(ticker, timeframe)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_fetch_tavily(query: str, ticker: str) -> Dict[str, Any]:
    return search_web_with_meta(query, ticker)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_fetch_news(query: str, ticker: str, days: int = 7) -> Dict[str, Any]:
    return fetch_recent_news_with_meta(query, ticker, days=days)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_quick_lookup(query: str) -> Dict[str, Any]:
    tavily_meta = search_web_with_meta(f"finance definition explanation {query}")
    results = tavily_meta.get("results", [])
    summary, llm_mode = summarize_lookup_with_gemini(query, results)
    return {
        "answer": summary,
        "tavily_mode": tavily_meta.get("source_mode", "mock"),
        "gemini_mode": llm_mode,
    }


# ── Constants & Session State Initialization ───────────────────────────────────
NAV_ITEMS = [
    "Dashboard",
    "Compare Stocks",
    "Portfolio",
    "Watchlist",
    "Research History",
]

SAMPLE_TICKERS = [
    ("INFY.NS", "Infosys"),
    ("AAPL", "Apple"),
    ("NVDA", "Nvidia"),
    ("TCS.NS", "TCS"),
]

PRESET_OPTIONS = {
    "Select a preset...": "",
    "Infosys (INFY.NS)": "INFY.NS",
    "TCS (TCS.NS)": "TCS.NS",
    "Reliance (RELIANCE.NS)": "RELIANCE.NS",
    "Apple (AAPL)": "AAPL",
    "Nvidia (NVDA)": "NVDA",
    "Microsoft (MSFT)": "MSFT",
    "Alphabet (GOOGL)": "GOOGL",
}

if "nav_page" not in st.session_state:
    st.session_state.nav_page = NAV_ITEMS[0]
if "query_input" not in st.session_state:
    st.session_state.query_input = ""
if "preset_pick" not in st.session_state:
    st.session_state.preset_pick = "Select a preset..."
if "pending_auto_run" not in st.session_state:
    st.session_state.pending_auto_run = False
if "validation_error" not in st.session_state:
    st.session_state.validation_error = ""
if "active_run" not in st.session_state:
    st.session_state.active_run = None
if st.session_state.get("run_history") is None:
    st.session_state.run_history = get_user_reports(user_id, limit=25)
if st.session_state.get("watchlist") is None:
    st.session_state.watchlist = get_user_watchlist(user_id)
if "portfolio_holdings" not in st.session_state:
    st.session_state.portfolio_holdings = [
        {"ticker": "INFY.NS", "quantity": 10.0},
        {"ticker": "TCS.NS", "quantity": 5.0},
    ]
if "qa_history" not in st.session_state:
    st.session_state.qa_history = {}
if "compare_results" not in st.session_state:
    st.session_state.compare_results = None
if "compare_ticker_a" not in st.session_state:
    st.session_state.compare_ticker_a = "INFY.NS"
if "compare_ticker_b" not in st.session_state:
    st.session_state.compare_ticker_b = "TCS.NS"
if "is_running" not in st.session_state:
    st.session_state.is_running = False
if "confirm_delete_id" not in st.session_state:
    st.session_state.confirm_delete_id = None

# Settings defaults (persisted across reruns & tabs)
if "cfg_ai_model" not in st.session_state:
    st.session_state.cfg_ai_model = "gemini-2.5-flash"
if "cfg_enable_web" not in st.session_state:
    st.session_state.cfg_enable_web = True
if "cfg_enable_news" not in st.session_state:
    st.session_state.cfg_enable_news = True
if "cfg_enable_bb" not in st.session_state:
    st.session_state.cfg_enable_bb = True
if "cfg_report_depth" not in st.session_state:
    st.session_state.cfg_report_depth = "Deep-Dive Memo"
if "cfg_risk_tone" not in st.session_state:
    st.session_state.cfg_risk_tone = "Balanced"
if "cfg_news_days" not in st.session_state:
    st.session_state.cfg_news_days = 7

# Safe pre-instantiation pending query consumer (prevents StreamlitWidgetAlreadyInstantiatedError)
if "pending_query" in st.session_state:
    _pq = st.session_state.pop("pending_query")
    if _pq:
        st.session_state.query_input = _pq


# ── Safe Callbacks (run BEFORE widgets are instantiated on rerun) ──────────────
def _queue_run(ticker: str):
    """Queue a ticker run safely from button on_click callbacks."""
    st.session_state.pending_query = ticker
    st.session_state.nav_page = NAV_ITEMS[0]
    st.session_state.validation_error = ""
    st.session_state.pending_auto_run = True


def _on_preset_change():
    """Safely handle preset dropdown selection without mutating instantiated widgets."""
    chosen = st.session_state.get("preset_pick", "Select a preset...")
    ticker = PRESET_OPTIONS.get(chosen, "")
    if ticker:
        st.session_state.query_input = ticker
        st.session_state.validation_error = ""
        st.session_state.pending_auto_run = True
        st.session_state.preset_pick = "Select a preset..."


def _switch_page(page: str):
    st.session_state.nav_page = page


# ── Formatting Helpers ─────────────────────────────────────────────────────────
def _fmt_currency(val, is_indian: bool) -> str:
    if val in (None, "", "N/A"):
        return "N/A"
    try:
        num = float(val)
        sym = "₹" if is_indian else "$"
        if is_indian:
            if abs(num) >= 1e7:
                return f"{sym}{num / 1e7:,.2f} Cr"
            if abs(num) >= 1e5:
                return f"{sym}{num / 1e5:,.2f} L"
            return f"{sym}{num:,.2f}"
        if abs(num) >= 1e12:
            return f"{sym}{num / 1e12:,.2f}T"
        if abs(num) >= 1e9:
            return f"{sym}{num / 1e9:,.2f}B"
        if abs(num) >= 1e6:
            return f"{sym}{num / 1e6:,.2f}M"
        return f"{sym}{num:,.2f}"
    except Exception:
        return str(val)


def _fmt_pct(val) -> str:
    if val in (None, "", "N/A"):
        return "N/A"
    try:
        num = float(val)
        if -1.0 <= num <= 1.0:
            num *= 100
        return f"{num:.2f}%"
    except Exception:
        return str(val)


def _fmt_ratio(val) -> str:
    if val in (None, "", "N/A"):
        return "N/A"
    try:
        return f"{float(val):.2f}x"
    except Exception:
        return str(val)


def _pill_html(label: str, mode: str) -> str:
    m = (mode or "mock").lower()
    cls = "aa-pill-ok" if m == "live" else ("aa-pill-err" if m == "failed" else "aa-pill-warn")
    state_txt = "Live" if m == "live" else ("Fallback" if m == "failed" else "Template")
    return f'<span class="aa-pill {cls}">{label}: {state_txt}</span>'


def _validate_query(raw: str) -> str | None:
    cleaned = (raw or "").strip()
    if not cleaned:
        return "Enter a company name or ticker symbol (e.g., Infosys, Apple, INFY.NS, AAPL)."
    if len(cleaned) < 2 or not any(ch.isalpha() for ch in cleaned):
        return "Please enter a valid company name or ticker symbol."
    return None


def _run_pipeline(query: str, config: Dict[str, Any], on_status=None) -> Dict[str, Any]:
    """Execute research workflow with per-agent timing, status tracking, and caching."""
    start = time.time()
    timings: Dict[str, float] = {}
    activity: List[Dict[str, Any]] = []

    def _log(agent: str, status: str, detail: str, duration: float = 0.0):
        activity.append({"agent": agent, "status": status, "detail": detail, "seconds": round(duration, 2)})
        if on_status:
            on_status(agent, detail)

    news_days = int(config.get("news_lookback_days", 7))
    report_depth = config.get("report_depth", "Deep-Dive Memo")
    risk_tone = config.get("risk_tone", "Balanced")
    ai_model = config.get("ai_model", "gemini-2.5-flash")
    enable_web = bool(config.get("enable_web", True))
    enable_news = bool(config.get("enable_news", True))
    enable_bb = bool(config.get("enable_bull_bear", True))

    # 1. Orchestrator
    t0 = time.time()
    _log("Orchestrator", "running", f"Resolving ticker for '{query}'")
    resolved_sym, res_method = resolve_ticker_with_meta(query)
    dt = time.time() - t0
    timings["Orchestrator"] = round(dt, 2)
    activity[-1].update({"status": "completed", "detail": f"Resolved to {resolved_sym}", "seconds": round(dt, 2)})

    # 2. Financial Data
    t0 = time.time()
    _log("Financial Data Agent", "running", f"Fetching fundamentals for {resolved_sym}")
    raw_fin = cached_fetch_financials(resolved_sym)
    if raw_fin.get("success"):
        ratios = raw_fin.get("ratios") or {}
        labels = {
            "market_cap": "Market Cap", "pe_ratio": "P/E Ratio", "eps": "EPS",
            "pb_ratio": "P/B Ratio", "ev_ebitda": "EV/EBITDA",
            "total_revenue": "Total Revenue", "net_income": "Net Profit",
            "total_debt": "Total Debt", "debt_to_equity": "Debt-to-Equity",
            "profit_margin": "Profit Margin", "operating_margin": "Operating Margin",
            "revenue_growth": "Revenue Growth (YoY)", "ebitda_growth": "EBITDA Growth (YoY)",
            "dividend_yield": "Dividend Yield",
        }
        missing = [lbl for k, lbl in labels.items() if ratios.get(k) in (None, "", "N/A")]
        fin_result = {
            "ticker": resolved_sym, "success": True,
            "source_mode": raw_fin.get("source_mode", "live"), "source_reason": "",
            "missing_metrics": missing, "raw_data": raw_fin,
            "markdown": format_financial_report(raw_fin),
        }
        fin_status, fin_detail = "completed", f"Retrieved ({len(missing)} missing metric(s))"
    else:
        fin_result = {
            "ticker": resolved_sym, "success": False,
            "source_mode": "failed", "source_reason": raw_fin.get("error", "Unavailable"),
            "missing_metrics": ["All financial metrics unavailable"],
            "error": raw_fin.get("error"), "markdown": f"Error: {raw_fin.get('error')}",
        }
        fin_status, fin_detail = "failed", raw_fin.get("error", "Data unavailable")
    dt = time.time() - t0
    timings["Financial Data Agent"] = round(dt, 2)
    activity[-1].update({"status": fin_status, "detail": fin_detail, "seconds": round(dt, 2)})

    # 3. Web Research
    t0 = time.time()
    if enable_web:
        _log("Web Research Agent", "running", f"Searching competitive positioning for {resolved_sym}")
        tavily_meta = cached_fetch_tavily(f"Perform market position analysis for {resolved_sym}", resolved_sym)
        tavily_results = tavily_meta.get("results", [])
        parts = ["### Web Research Findings: Competitor Analysis\n"]
        citations = []
        for idx, res in enumerate(tavily_results):
            url = res.get("url", "#")
            date = res.get("published_date", "2026-07-01")
            src = url.split("//")[-1].split("/")[0].replace("www.", "") if url and url != "#" else "Search Index"
            tag = f"[[Source: {src}, {date}]]({url})" if url.startswith("http") else f"[Source: {src}, {date}]"
            citations.append({"index": idx + 1, "title": res.get("title", "Article"), "source": src, "url": url, "date": date})
            parts.append(f"- {res.get('content', '')} {tag}")
        web_summary = "\n\n".join(parts) if tavily_results else "No competitive research located."
        web_result = {
            "success": bool(tavily_results), "source_mode": tavily_meta.get("source_mode", "mock"),
            "source_reason": tavily_meta.get("reason", ""), "summary": web_summary,
            "citations": citations, "word_count": len(web_summary.split()),
        }
        w_status, w_detail = "completed", f"{len(citations)} citation(s) ({web_result['source_mode']})"
    else:
        web_result = {
            "success": True, "source_mode": "mock", "source_reason": "Disabled in settings",
            "summary": "Web Research skipped by configuration. [Source: Config]", "citations": [], "word_count": 6,
        }
        w_status, w_detail = "skipped", "Disabled in Settings"
    dt = time.time() - t0
    timings["Web Research Agent"] = round(dt, 2)
    activity.append({"agent": "Web Research Agent", "status": w_status, "detail": w_detail, "seconds": round(dt, 2)})

    # 4. News Agent
    t0 = time.time()
    if enable_news:
        _log("News Agent", "running", f"Scanning {news_days}-day headlines for {resolved_sym}")
        news_meta = cached_fetch_news(resolved_sym, resolved_sym, days=news_days)
        articles = news_meta.get("articles", [])
        digest_parts = [f"### Recent News & Sentiment Analysis (Last {news_days} Days)"]
        items = []
        for art in articles:
            title = art.get("title", "Headline")
            desc = art.get("description", "")
            src = art.get("source", "Publisher")
            date_str = (art.get("published_at") or "")[:10] or "N/A"
            url = art.get("url", "#")
            rel, sent = evaluate_relevance_and_sentiment(title, desc)
            items.append({"title": title, "source": src, "date": date_str, "url": url, "description": desc, "relevance": rel, "sentiment": sent})
            cite = f"[[{src}, {date_str}]]({url})" if url.startswith("http") else f"[Source: {src}, {date_str}]"
            digest_parts.append(f"- **{title}** {cite}\n  - *Impact Relevance*: **{rel}** | *Sentiment*: **{sent}**\n  - *Summary*: {desc}")
        pos_c = sum(1 for it in items if it["sentiment"] == "Positive")
        neg_c = sum(1 for it in items if it["sentiment"] in ("Cautious", "Negative"))
        neu_c = sum(1 for it in items if it["sentiment"] == "Neutral")
        score = round(((pos_c - neg_c) / max(len(items), 1)) * 100)
        label = "Positive" if score >= 20 else ("Negative" if score <= -20 else "Neutral")
        news_result = {
            "success": True, "source_mode": news_meta.get("source_mode", "mock"),
            "source_reason": news_meta.get("reason", ""), "lookback_days": news_days,
            "digest": "\n\n".join(digest_parts) if articles else f"No material news in the last {news_days} days.",
            "items": items,
            "sentiment_summary": {
                "positive": pos_c, "negative": neg_c, "neutral": neu_c,
                "total": len(items), "score": score, "label": label,
                "major_events_count": sum(1 for it in items if it["relevance"] == "High"),
            },
        }
        n_status, n_detail = "completed", f"{len(items)} article(s), sentiment {label} ({score:+d})"
    else:
        news_result = {
            "success": True, "source_mode": "mock", "source_reason": "Disabled in settings",
            "lookback_days": news_days, "digest": "News Agent skipped by configuration.", "items": [],
            "sentiment_summary": {"positive": 0, "negative": 0, "neutral": 0, "total": 0, "score": 0, "label": "Neutral", "major_events_count": 0},
        }
        n_status, n_detail = "skipped", "Disabled in Settings"
    dt = time.time() - t0
    timings["News Agent"] = round(dt, 2)
    activity.append({"agent": "News Agent", "status": n_status, "detail": n_detail, "seconds": round(dt, 2)})

    # 5. Bull vs Bear Synthesis
    t0 = time.time()
    if enable_bb:
        _log("Bull vs Bear Synthesis", "running", "Evaluating bull and bear arguments")
        bb_in = {"financial_data": fin_result, "web_research": [web_result], "news_data": news_result, "ai_model": ai_model, "risk_tone": risk_tone}
        bull_res = run_bull_agent(bb_in)
        bear_res = run_bear_agent(bb_in)
        synth_res = run_synthesis_agent(bull_res, bear_res, bb_in)
        bb_status, bb_detail = "completed", f"Stance: {synth_res.get('stance', 'Balanced')}"
    else:
        bull_res, bear_res, synth_res = {}, {}, {}
        bb_status, bb_detail = "skipped", "Disabled in Settings"
    dt = time.time() - t0
    timings["Bull vs Bear Synthesis"] = round(dt, 2)
    activity.append({"agent": "Bull vs Bear Synthesis", "status": bb_status, "detail": bb_detail, "seconds": round(dt, 2)})

    # 6. Writer & Critic loop
    critic_feedback: List[str] = []
    critic_history: List[Dict[str, Any]] = []
    verdict = "REVISE"
    loop_count = 0
    writer_res: Dict[str, Any] = {}
    t_w = 0.0
    t_c = 0.0
    while loop_count < 2:
        t0 = time.time()
        _log("Writer Agent", "running", f"Drafting {report_depth}")
        writer_res = run_writer({
            "financial_data": fin_result, "web_research": [web_result], "news_data": news_result,
            "bull_case": bull_res, "bear_case": bear_res, "synthesis": synth_res,
            "critic_feedback": critic_feedback, "news_lookback_days": news_days,
            "report_depth": report_depth, "risk_tone": risk_tone, "ai_model": ai_model,
        })
        t_w += time.time() - t0

        t0 = time.time()
        _log("Critic Agent", "running", "Checking citations, sections & metric integrity")
        critic_res = run_critic(writer_res["draft"], {"financial_data": fin_result, "web_research": [web_result], "news_data": news_result})
        t_c += time.time() - t0
        loop_count += 1
        verdict = critic_res["status"]
        critic_feedback.append(critic_res["feedback"])
        critic_history.append({
            "iteration": loop_count, "status": verdict, "feedback": critic_res["feedback"],
            "issues": critic_res.get("issues", []), "checks": critic_res.get("checks", []),
        })
        if verdict == "APPROVED":
            break

    timings["Writer Agent"] = round(t_w, 2)
    timings["Critic Agent"] = round(t_c, 2)
    activity.append({"agent": "Writer Agent", "status": "completed", "detail": f"{writer_res.get('word_count', 0)} words ({writer_res.get('source_mode', 'mock')})", "seconds": round(t_w, 2)})
    activity.append({"agent": "Critic Agent", "status": "completed", "detail": f"{verdict} ({loop_count} pass)", "seconds": round(t_c, 2)})

    final_activity = []
    seen = set()
    for entry in reversed(activity):
        if entry["agent"] not in seen and entry["status"] != "running":
            seen.add(entry["agent"])
            final_activity.append(entry)
    final_activity.reverse()

    return {
        "id": f"{resolved_sym}_{user_id}_{int(time.time() * 1000)}",
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "query": query,
        "ticker": resolved_sym,
        "resolution_method": res_method,
        "config": dict(config),
        "elapsed": round(time.time() - start, 2),
        "state": {
            "query": query, "ticker": resolved_sym, "financial_data": fin_result,
            "web_research": [web_result], "news_data": news_result,
            "bull_case": bull_res, "bear_case": bear_res, "synthesis": synth_res,
            "draft": writer_res.get("draft", ""), "references": writer_res.get("references", []),
            "critic_verdict": verdict, "critic_history": critic_history,
            "node_timings": timings, "activity": final_activity, "loop_count": loop_count,
        },
        "source_health": {
            "yFinance": fin_result.get("source_mode", "failed"),
            "Tavily": web_result.get("source_mode", "mock"),
            "NewsAPI": news_result.get("source_mode", "mock"),
            "Gemini": writer_res.get("source_mode", "mock"),
        },
    }


def _persist_report(record: Dict[str, Any]):
    st.session_state.run_history.insert(0, record)
    st.session_state.run_history = st.session_state.run_history[:25]
    save_user_report(user_id, record)


# ══════════════════════════════════════════════════════════════════════════════
# TOP APPLICATION HEADER & CONSOLIDATED SETTINGS POPOVER
# ══════════════════════════════════════════════════════════════════════════════
hdr_brand, hdr_user = st.columns([4.2, 1.8])
with hdr_brand:
    st.markdown(
        """
        <div style="padding: 4px 0;">
            <div style="font-size:1.55rem; font-weight:700; letter-spacing:-0.03em; line-height:1.15;">
                AlphaAgents <span class="aa-pill aa-pill-accent" style="vertical-align:middle; margin-left:6px;">v2.0</span>
            </div>
            <div style="font-size:0.82rem; opacity:0.72; margin-top:2px;">
                Institutional AI Equity Research Platform
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with hdr_user:
    st.markdown(
        f"<div style='text-align:right; font-size:0.84rem; font-weight:600; margin-bottom:6px;'>{current_user['full_name']}</div>",
        unsafe_allow_html=True,
    )
    uc1, uc2 = st.columns([1.15, 1.0])
    with uc1:
        with st.popover("⚙️ Settings", use_container_width=True):
            tab_app, tab_sec, tab_keys, tab_sys = st.tabs(["Appearance", "Security", "API Keys", "System"])

            with tab_app:
                st.caption("Choose your interface theme")
                new_theme = st.radio(
                    "Theme",
                    ["Dark", "Light"],
                    horizontal=True,
                    index=0 if active_theme == "Dark" else 1,
                    key="popover_theme_radio",
                )
                if new_theme != active_theme:
                    st.session_state.theme = new_theme
                    update_user_theme(user_id, new_theme)
                    st.rerun()

            with tab_sec:
                st.caption(f"Signed in as **{current_user['email']}**")
                with st.form("pop_profile_form"):
                    new_name = st.text_input("Display name", value=current_user["full_name"])
                    if st.form_submit_button("Update Name", use_container_width=True, type="secondary"):
                        ok, msg = update_user_profile(user_id, new_name)
                        if ok:
                            st.session_state.user["full_name"] = new_name.strip()
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)

                with st.form("pop_pw_form"):
                    cur_pw = st.text_input("Current password", type="password")
                    nxt_pw = st.text_input("New password", type="password")
                    cfm_pw = st.text_input("Confirm new password", type="password")
                    if st.form_submit_button("Change Password", use_container_width=True, type="primary"):
                        ok, msg = change_user_password(user_id, cur_pw, nxt_pw, cfm_pw)
                        if ok:
                            st.success(msg)
                        else:
                            st.error(msg)

            with tab_keys:
                st.caption("Connection status & optional session overrides (keys are never stored or displayed).")
                st.markdown(
                    f"- Gemini: **{'Configured' if os.getenv('GOOGLE_API_KEY') else 'Template'}**  \n"
                    f"- Tavily: **{'Configured' if os.getenv('TAVILY_API_KEY') else 'Fallback'}**  \n"
                    f"- NewsAPI: **{'Configured' if os.getenv('NEWS_API_KEY') else 'Fallback'}**  \n"
                    f"- yFinance: **Public endpoint**"
                )
                with st.form("pop_api_keys_form"):
                    k_gem = st.text_input("GOOGLE_API_KEY", type="password", placeholder="Leave blank to keep existing")
                    k_tav = st.text_input("TAVILY_API_KEY", type="password", placeholder="Leave blank to keep existing")
                    k_news = st.text_input("NEWS_API_KEY", type="password", placeholder="Leave blank to keep existing")
                    if st.form_submit_button("Apply for Session", use_container_width=True, type="secondary"):
                        updated = False
                        if k_gem.strip():
                            os.environ["GOOGLE_API_KEY"] = k_gem.strip()
                            updated = True
                        if k_tav.strip():
                            os.environ["TAVILY_API_KEY"] = k_tav.strip()
                            updated = True
                        if k_news.strip():
                            os.environ["NEWS_API_KEY"] = k_news.strip()
                            updated = True
                        if updated:
                            st.success("Session API keys updated.")
                        else:
                            st.info("No changes entered.")

            with tab_sys:
                st.caption("**Advanced Settings**")
                st.session_state.cfg_ai_model = st.selectbox(
                    "AI Model",
                    ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash", "Template Only"],
                    index=["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash", "Template Only"].index(st.session_state.cfg_ai_model),
                )
                st.session_state.cfg_report_depth = st.selectbox(
                    "Report depth",
                    ["Deep-Dive Memo", "Brief Summary"],
                    index=0 if st.session_state.cfg_report_depth == "Deep-Dive Memo" else 1,
                )
                st.session_state.cfg_risk_tone = st.selectbox(
                    "Risk tone",
                    ["Balanced", "Conservative", "Growth-Focused"],
                    index=["Balanced", "Conservative", "Growth-Focused"].index(st.session_state.cfg_risk_tone),
                )
                _days_opts = [7, 14, 30]
                st.session_state.cfg_news_days = st.selectbox(
                    "News lookback (days)",
                    _days_opts,
                    index=_days_opts.index(st.session_state.cfg_news_days) if st.session_state.cfg_news_days in _days_opts else 0,
                )
                st.session_state.cfg_enable_web = st.checkbox("Web Research (Tavily)", value=st.session_state.cfg_enable_web)
                st.session_state.cfg_enable_news = st.checkbox("News & Sentiment (NewsAPI)", value=st.session_state.cfg_enable_news)
                st.session_state.cfg_enable_bb = st.checkbox("Bull vs Bear Synthesis", value=st.session_state.cfg_enable_bb)

                if st.button("Clear Cache (1h TTL)", use_container_width=True, type="secondary"):
                    cached_fetch_financials.clear()
                    cached_fetch_history.clear()
                    cached_fetch_tavily.clear()
                    cached_fetch_news.clear()
                    cached_quick_lookup.clear()
                    st.success("API cache cleared.")

                st.caption("**Agent Activity Log**")
                _ar = st.session_state.get("active_run")
                _act = ((_ar.get("state") or {}).get("activity") or []) if _ar else []
                if _act:
                    for item in _act:
                        _st = item.get("status", "pending")
                        _dot = "🟢" if _st == "completed" else ("🔴" if _st == "failed" else "⚪")
                        st.caption(f"{_dot} **{item.get('agent')}** ({item.get('seconds', 0):.2f}s) — {item.get('detail', '')}")
                else:
                    st.caption("No research runs yet in this session.")

    with uc2:
        if st.button("Sign Out", use_container_width=True, type="secondary"):
            logout_session(st.session_state.get("auth_token"))
            for k in ("auth_token", "user", "active_run", "run_history", "watchlist", "theme_synced_for", "compare_results", "qa_history"):
                st.session_state[k] = None if k in ("auth_token", "user", "active_run", "run_history", "watchlist") else {}
            st.session_state.theme_synced_for = None
            st.rerun()

run_config = {
    "ai_model": st.session_state.cfg_ai_model,
    "news_lookback_days": st.session_state.cfg_news_days,
    "report_depth": st.session_state.cfg_report_depth,
    "risk_tone": st.session_state.cfg_risk_tone,
    "enable_web": st.session_state.cfg_enable_web,
    "enable_news": st.session_state.cfg_enable_news,
    "enable_bull_bear": st.session_state.cfg_enable_bb,
}

# ── Horizontal Primary Navigation Bar ──────────────────────────────────────────
if _HAS_OPTION_MENU:
    _selected_nav = _option_menu(
        menu_title=None,
        options=NAV_ITEMS,
        icons=["speedometer2", "bar-chart", "briefcase", "star", "clock-history"],
        orientation="horizontal",
        default_index=NAV_ITEMS.index(st.session_state.nav_page) if st.session_state.nav_page in NAV_ITEMS else 0,
        styles={
            "container": {"padding": "4px", "background-color": tokens["bg_surface"], "border": f"1px solid {tokens['border']}", "border-radius": "10px"},
            "nav-link": {"font-size": "0.86rem", "color": tokens["text_secondary"], "border-radius": "8px"},
            "nav-link-selected": {"background-color": tokens["accent"], "color": "#ffffff", "font-weight": "600"},
        },
    )
    if _selected_nav != st.session_state.nav_page:
        st.session_state.nav_page = _selected_nav
        st.rerun()
else:
    _nav_cols = st.columns(len(NAV_ITEMS))
    for col, label in zip(_nav_cols, NAV_ITEMS):
        with col:
            is_active = st.session_state.nav_page == label
            st.button(
                label,
                key=f"topnav_{label}",
                use_container_width=True,
                type="primary" if is_active else "secondary",
                on_click=_switch_page,
                args=(label,),
            )

st.markdown('<div class="aa-topnav-divider"></div>', unsafe_allow_html=True)

nav_page = st.session_state.nav_page


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 1: DASHBOARD (Executive, Presentation-Ready)
# ══════════════════════════════════════════════════════════════════════════════
if nav_page == NAV_ITEMS[0]:
    # Compact Search Hero — single horizontal row [3, 2, 1]
    sc1, sc2, sc3 = st.columns([3, 2, 1])
    with sc1:
        query_text = st.text_input(
            "Company or ticker",
            key="query_input",
            placeholder="Search company or ticker (e.g., Infosys, Apple, NVDA, TCS.NS)",
            label_visibility="collapsed",
        )
    with sc2:
        st.selectbox(
            "Preset",
            list(PRESET_OPTIONS.keys()),
            key="preset_pick",
            on_change=_on_preset_change,
            label_visibility="collapsed",
        )
    with sc3:
        run_clicked = st.button("Analyze", use_container_width=True, type="primary")

    # Subtle pill-style quick-pick ticker buttons directly underneath
    pcols = st.columns([1.2, 1.0, 1.0, 1.1, 3.7])
    for col, (sym, name) in zip(pcols[:4], SAMPLE_TICKERS):
        with col:
            st.button(
                f"{sym} · {name}",
                key=f"sample_{sym}",
                use_container_width=True,
                type="secondary",
                on_click=_queue_run,
                args=(sym,),
            )

    should_run = False
    if st.session_state.pending_auto_run:
        st.session_state.pending_auto_run = False
        should_run = True
    elif run_clicked:
        err = _validate_query(query_text)
        if err:
            st.session_state.validation_error = err
        else:
            st.session_state.validation_error = ""
            should_run = True

    if st.session_state.validation_error:
        st.markdown(f'<div class="aa-banner-warn" style="margin-top:8px;">{st.session_state.validation_error}</div>', unsafe_allow_html=True)

    if should_run and not st.session_state.is_running:
        st.session_state.is_running = True
        status_ph = st.empty()
        try:
            with st.spinner("Running multi-agent equity research..."):
                def _on_status(agent, detail):
                    status_ph.markdown(
                        f'<div class="aa-banner-info"><b>{agent}:</b> {detail}</div>',
                        unsafe_allow_html=True,
                    )
                rec = _run_pipeline(st.session_state.query_input.strip(), run_config, on_status=_on_status)
                st.session_state.active_run = rec
                _persist_report(rec)
        except Exception as exc:
            st.error(f"Research workflow failed: {exc}")
            logging.exception("Research workflow error")
        finally:
            st.session_state.is_running = False
            status_ph.empty()
        st.rerun()

    active_run = st.session_state.active_run
    if active_run is None:
        st.markdown(
            """
            <div class="aa-card" style="margin-top:18px; padding:26px 28px;">
                <h3 style="margin:0 0 6px 0; font-weight:600;">Institutional Equity Research, Ready in Seconds</h3>
                <p style="margin:0; opacity:0.8; font-size:0.92rem;">
                    Enter a company name or select a preset above to generate live fundamentals, interactive price charts,
                    Bull vs Bear synthesis, sentiment scoring, and presentation-ready exports.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        state = active_run["state"]
        run_id = active_run["id"]
        ticker = active_run["ticker"]
        health = active_run.get("source_health", {})
        fin_wrap = state.get("financial_data") or {}
        raw_fin = fin_wrap.get("raw_data") or {}
        details = raw_fin.get("company_details") or {}
        ratios = raw_fin.get("ratios") or {}
        price = raw_fin.get("price_summary") or {}
        tech = raw_fin.get("technicals") or {}
        missing = fin_wrap.get("missing_metrics") or []
        is_in = ticker.upper().endswith((".NS", ".BO"))
        company_name = details.get("name") or ticker
        fetched_at = raw_fin.get("fetched_at") or active_run.get("timestamp", "")
        news_data = state.get("news_data") or {}
        news_items = news_data.get("items") or []
        sent_sum = news_data.get("sentiment_summary") or {}
        bull_case = state.get("bull_case") or {}
        bear_case = state.get("bear_case") or {}
        synthesis = state.get("synthesis") or {}
        draft = state.get("draft", "")
        verdict = state.get("critic_verdict", "APPROVED")

        hdr_l, hdr_r = st.columns([4.8, 1.2])
        with hdr_l:
            st.markdown(
                f'<div class="aa-section-title" style="border:none; margin-bottom:2px;">{company_name} ({ticker})</div>'
                f'<div style="font-size:0.78rem; color:{tokens["text_muted"]}; margin-bottom:10px;">'
                f'{details.get("sector", "N/A")} · Updated {fetched_at} · Review: {verdict}</div>',
                unsafe_allow_html=True,
            )
        with hdr_r:
            in_wl = ticker.upper() in [w.upper() for w in st.session_state.watchlist]
            if st.button("Saved" if in_wl else "Save to Watchlist", key=f"wl_{run_id}", use_container_width=True, type="secondary"):
                if in_wl:
                    remove_user_watchlist(user_id, ticker)
                    st.session_state.watchlist = [w for w in st.session_state.watchlist if w.upper() != ticker.upper()]
                else:
                    add_user_watchlist(user_id, ticker)
                    st.session_state.watchlist.append(ticker.upper())
                st.rerun()

        d_chg = price.get("daily_change")
        d_pct = price.get("daily_change_pct")
        if d_chg is not None and d_pct is not None:
            d_cls = "aa-pos" if d_chg >= 0 else "aa-neg"
            sign = "+" if d_chg >= 0 else ""
            d_html = f'<span class="{d_cls}">{sign}{d_chg:.2f} ({sign}{d_pct:.2f}%)</span> today'
        else:
            d_html = f'1Y Return: {_fmt_pct(price.get("one_year_return_pct"))}'

        low_52w = _fmt_currency(price.get("fifty_two_week_low"), is_in)
        high_52w = _fmt_currency(price.get("fifty_two_week_high"), is_in)

        k1, k2, k3, k4 = st.columns(4)
        for col, lbl, val, sub in [
            (k1, "Current Price", _fmt_currency(price.get("current_price"), is_in), d_html),
            (k2, "Market Cap", _fmt_currency(ratios.get("market_cap"), is_in), f"1Y: {_fmt_pct(price.get('one_year_return_pct'))}"),
            (k3, "P/E Ratio", _fmt_ratio(ratios.get("pe_ratio")), f"EPS: {_fmt_currency(ratios.get('eps'), is_in)}"),
            (k4, "52-Week Range", f"{low_52w} – {high_52w}" if low_52w != "N/A" else "N/A", f"P/B: {_fmt_ratio(ratios.get('pb_ratio'))}"),
        ]:
            with col:
                st.markdown(f'<div class="aa-kpi"><div class="aa-kpi-label">{lbl}</div><div class="aa-kpi-value">{val}</div><div class="aa-kpi-sub">{sub}</div></div>', unsafe_allow_html=True)

        st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
        f1, f2, f3, f4 = st.columns(4)
        for col, lbl, val, sub in [
            (f1, "Total Revenue", _fmt_currency(ratios.get("total_revenue"), is_in), f"Growth: {_fmt_pct(ratios.get('revenue_growth'))}"),
            (f2, "Net Profit", _fmt_currency(ratios.get("net_income"), is_in), f"Margin: {_fmt_pct(ratios.get('profit_margin'))}"),
            (f3, "Total Debt", _fmt_currency(ratios.get("total_debt"), is_in), f"D/E: {_fmt_ratio(ratios.get('debt_to_equity'))}"),
            (f4, "Dividend Yield", _fmt_pct(ratios.get("dividend_yield")), f"Op. Margin: {_fmt_pct(ratios.get('operating_margin'))}"),
        ]:
            with col:
                st.markdown(f'<div class="aa-kpi"><div class="aa-kpi-label">{lbl}</div><div class="aa-kpi-value">{val}</div><div class="aa-kpi-sub">{sub}</div></div>', unsafe_allow_html=True)

        if missing:
            st.markdown(
                f'<div class="aa-banner-warn" style="margin-top:10px;">Missing metrics from live data (not estimated): <b>{", ".join(missing)}</b></div>',
                unsafe_allow_html=True,
            )

        # Interactive Stock Chart
        ch_l, ch_r = st.columns([3, 3])
        with ch_l:
            st.markdown('<div class="aa-section-title">Price Performance</div>', unsafe_allow_html=True)
        with ch_r:
            st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
            tf = st.radio("Timeframe", ["1D", "1W", "1M", "6M", "1Y", "5Y"], index=4, horizontal=True, key=f"tf_{run_id}", label_visibility="collapsed")

        hist_res = cached_fetch_history(ticker, tf) if fin_wrap.get("success") else {"records": []}
        recs = hist_res.get("records") or raw_fin.get("price_history") or []
        if recs:
            df_p = pd.DataFrame(recs)
            df_p["close"] = pd.to_numeric(df_p["close"], errors="coerce")
            df_p = df_p.dropna(subset=["close"])
            if not df_p.empty:
                line_chart = (
                    alt.Chart(df_p)
                    .mark_area(
                        line={"color": tokens["accent"], "width": 2},
                        color=alt.Gradient(
                            gradient="linear",
                            stops=[
                                alt.GradientStop(color=tokens["accent_soft"], offset=0),
                                alt.GradientStop(color="rgba(59,130,246,0.01)", offset=1),
                            ],
                            x1=1, x2=1, y1=1, y2=0,
                        ),
                    )
                    .encode(
                        x=alt.X("date:N", title="", axis=alt.Axis(labelAngle=-30, labelLimit=80)),
                        y=alt.Y("close:Q", title="Price", scale=alt.Scale(zero=False)),
                        tooltip=["date:N", alt.Tooltip("close:Q", format=",.2f"), alt.Tooltip("high:Q", format=",.2f"), alt.Tooltip("low:Q", format=",.2f")],
                    )
                    .interactive()
                )
                st.altair_chart(style_altair_chart(line_chart, active_theme, height=260), use_container_width=True)

        # Research & AI Analysis Tabs
        st.markdown('<div class="aa-section-title">Research &amp; AI Analysis</div>', unsafe_allow_html=True)
        tab_rep, tab_bb, tab_news, tab_chat = st.tabs([
            "Investment Memo",
            "Bull vs Bear",
            f"News & Sentiment ({len(news_items)})",
            "Ask AI",
        ])

        with tab_rep:
            if draft:
                e1, e2, e3, e4 = st.columns(4)
                with e1:
                    st.download_button("Markdown (.md)", draft, f"AlphaAgents_{ticker}_memo.md", "text/markdown", use_container_width=True)
                with e2:
                    st.download_button("PDF (.pdf)", generate_memo_pdf(draft, title=f"AlphaAgents - {company_name} ({ticker})"), f"AlphaAgents_{ticker}_memo.pdf", "application/pdf", use_container_width=True)
                with e3:
                    st.download_button("Excel (.xlsx)", generate_report_excel(active_run), f"AlphaAgents_{ticker}_report.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)
                with e4:
                    raw_export = {
                        "ticker": ticker, "fetched_at": fetched_at, "config": active_run.get("config", {}),
                        "source_health": health, "financials": {k: v for k, v in raw_fin.items() if k != "price_history"},
                        "news_data": news_data, "bull_case": bull_case, "bear_case": bear_case, "synthesis": synthesis,
                    }
                    st.download_button("JSON (.json)", json.dumps(raw_export, indent=2, default=str), f"AlphaAgents_{ticker}_raw.json", "application/json", use_container_width=True)

                st.markdown('<div class="aa-memo">', unsafe_allow_html=True)
                st.markdown(draft)
                st.markdown("</div>", unsafe_allow_html=True)

        with tab_bb:
            if bull_case or bear_case:
                b1, b2 = st.columns(2)
                with b1:
                    st.markdown(f'<div class="aa-bull"><b>Bull Case</b> · Score {bull_case.get("score", "N/A")}/100</div>', unsafe_allow_html=True)
                    for p in bull_case.get("points", []):
                        st.markdown(f"- {p}")
                with b2:
                    st.markdown(f'<div class="aa-bear"><b>Bear Case</b> · Score {bear_case.get("score", "N/A")}/100</div>', unsafe_allow_html=True)
                    for p in bear_case.get("points", []):
                        st.markdown(f"- {p}")
                st.markdown(f'<div class="aa-banner-info"><b>Balanced Synthesis — {synthesis.get("stance", "Balanced")}:</b> {synthesis.get("summary", "")}</div>', unsafe_allow_html=True)
            else:
                st.info("Bull vs Bear analysis is disabled in Settings → System.")

        with tab_news:
            if sent_sum:
                ns1, ns2, ns3 = st.columns(3)
                for col, lbl, val in [
                    (ns1, "Overall Sentiment", f"{sent_sum.get('label', 'Neutral')} ({sent_sum.get('score', 0):+d})"),
                    (ns2, "Pos / Neg / Neu", f"{sent_sum.get('positive',0)} / {sent_sum.get('negative',0)} / {sent_sum.get('neutral',0)}"),
                    (ns3, "High-Impact Events", str(sent_sum.get("major_events_count", 0))),
                ]:
                    with col:
                        st.markdown(f'<div class="aa-kpi"><div class="aa-kpi-label">{lbl}</div><div class="aa-kpi-value" style="font-size:1.05rem;">{val}</div></div>', unsafe_allow_html=True)

                df_s = pd.DataFrame([
                    {"Sentiment": "Positive", "Count": sent_sum.get("positive", 0), "Color": tokens["success"]},
                    {"Sentiment": "Neutral", "Count": sent_sum.get("neutral", 0), "Color": tokens["text_muted"]},
                    {"Sentiment": "Negative", "Count": sent_sum.get("negative", 0), "Color": tokens["danger"]},
                ])
                s_chart = alt.Chart(df_s).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
                    x=alt.X("Sentiment:N", title="", axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("Count:Q", title="Articles"),
                    color=alt.Color("Color:N", scale=None),
                    tooltip=["Sentiment", "Count"],
                )
                st.altair_chart(style_altair_chart(s_chart, active_theme, height=160), use_container_width=True)

            for it in news_items:
                s_lbl = "Negative" if it.get("sentiment") == "Cautious" else it.get("sentiment", "Neutral")
                url = it.get("url", "#")
                t_md = f"[{it.get('title')}]({url})" if str(url).startswith("http") else it.get("title")
                st.markdown(f"**{t_md}** — *{it.get('source')} · {it.get('date')} · {s_lbl}*")
                if it.get("description"):
                    st.caption(it["description"])

        with tab_chat:
            qa_key = f"{ticker}::{run_id}"
            chat_log = st.session_state.qa_history.setdefault(qa_key, [])
            for msg in chat_log:
                with st.chat_message(msg["role"]):
                    st.markdown(msg["content"])

            with st.form(key=f"chat_form_{run_id}", clear_on_submit=True):
                cc1, cc2 = st.columns([5, 1])
                with cc1:
                    fq = st.text_input("Question", placeholder=f"Ask about {ticker}'s valuation, news, risks, or a financial term…", label_visibility="collapsed")
                with cc2:
                    ask_btn = st.form_submit_button("Ask", use_container_width=True, type="primary")
            if ask_btn and fq and fq.strip():
                q_s = fq.strip()
                chat_log.append({"role": "user", "content": q_s})
                with st.spinner("Answering..."):
                    if is_company_related(q_s, active_run) or any(w in q_s.lower() for w in ("valuation", "risk", "news", "margin", "debt", "growth", "price")):
                        ans, _ = answer_followup_question(q_s, active_run, chat_log)
                    else:
                        ans = cached_quick_lookup(q_s)["answer"]
                chat_log.append({"role": "assistant", "content": ans})
                st.rerun()

        # Secondary technical diagnostics tucked neatly away
        with st.expander("System Diagnostics & Agent Activity", expanded=False):
            st.markdown(
                "".join(_pill_html(k, health.get(k, "mock")) for k in ("yFinance", "Tavily", "NewsAPI", "Gemini")),
                unsafe_allow_html=True,
            )
            act = state.get("activity") or []
            if act:
                st.dataframe(pd.DataFrame(act), hide_index=True, use_container_width=True)
            if tech.get("available"):
                st.caption(
                    f"Technicals — SMA-20: {tech.get('sma_20')} · SMA-50: {tech.get('sma_50')} · "
                    f"RSI-14: {tech.get('rsi_14')} · Volatility: {tech.get('volatility_pct')}% · Signal: {tech.get('signal')}"
                )
            for entry in (state.get("critic_history") or []):
                st.caption(f"Critic Pass {entry.get('iteration')}: {entry.get('status')} — {entry.get('feedback')}")


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 2: COMPARE STOCKS
# ══════════════════════════════════════════════════════════════════════════════
elif nav_page == NAV_ITEMS[1]:
    c1, c2, c3 = st.columns([2.2, 2.2, 1.2])
    with c1:
        ticker_a = st.text_input("Stock A", key="compare_ticker_a", placeholder="e.g., INFY.NS")
    with c2:
        ticker_b = st.text_input("Stock B", key="compare_ticker_b", placeholder="e.g., TCS.NS")
    with c3:
        st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
        cmp_go = st.button("Compare", use_container_width=True, type="primary")

    if cmp_go:
        if _validate_query(ticker_a) or _validate_query(ticker_b):
            st.markdown('<div class="aa-banner-warn">Enter two valid tickers or company names to compare.</div>', unsafe_allow_html=True)
        else:
            with st.spinner(f"Comparing {ticker_a} and {ticker_b}..."):
                ra = _run_pipeline(ticker_a.strip(), run_config)
                rb = _run_pipeline(ticker_b.strip(), run_config)
                st.session_state.compare_results = (ra, rb)
                _persist_report(rb)
                _persist_report(ra)
                st.rerun()

    cmp = st.session_state.compare_results
    if not cmp:
        st.markdown('<div class="aa-card"><p style="margin:0;">Enter two tickers above and click <b>Compare</b> for a side-by-side table, comparative charts, and key takeaways.</p></div>', unsafe_allow_html=True)
    else:
        run_a, run_b = cmp
        sa, sb = run_a["state"], run_b["state"]
        fa = (sa.get("financial_data") or {}).get("raw_data") or {}
        fb = (sb.get("financial_data") or {}).get("raw_data") or {}
        ra, rb = fa.get("ratios") or {}, fb.get("ratios") or {}
        pa, pb = fa.get("price_summary") or {}, fb.get("price_summary") or {}
        ina = run_a["ticker"].upper().endswith((".NS", ".BO"))
        inb = run_b["ticker"].upper().endswith((".NS", ".BO"))

        rows = [
            ("Price", _fmt_currency(pa.get("current_price"), ina), _fmt_currency(pb.get("current_price"), inb)),
            ("Market Cap", _fmt_currency(ra.get("market_cap"), ina), _fmt_currency(rb.get("market_cap"), inb)),
            ("Revenue", _fmt_currency(ra.get("total_revenue"), ina), _fmt_currency(rb.get("total_revenue"), inb)),
            ("Net Profit", _fmt_currency(ra.get("net_income"), ina), _fmt_currency(rb.get("net_income"), inb)),
            ("EPS", _fmt_currency(ra.get("eps"), ina), _fmt_currency(rb.get("eps"), inb)),
            ("P/E Ratio", _fmt_ratio(ra.get("pe_ratio")), _fmt_ratio(rb.get("pe_ratio"))),
            ("Total Debt", _fmt_currency(ra.get("total_debt"), ina), _fmt_currency(rb.get("total_debt"), inb)),
            ("Operating Margin", _fmt_pct(ra.get("operating_margin")), _fmt_pct(rb.get("operating_margin"))),
            ("Revenue Growth", _fmt_pct(ra.get("revenue_growth")), _fmt_pct(rb.get("revenue_growth"))),
            ("1Y Return", _fmt_pct(pa.get("one_year_return_pct")), _fmt_pct(pb.get("one_year_return_pct"))),
            ("Bull/Bear Stance", (sa.get("synthesis") or {}).get("stance", "N/A"), (sb.get("synthesis") or {}).get("stance", "N/A")),
        ]
        st.dataframe(pd.DataFrame(rows, columns=["Metric", run_a["ticker"], run_b["ticker"]]), use_container_width=True, hide_index=True)

        def _pn(v):
            try:
                f = float(v)
                return round(f * 100 if -1 <= f <= 1 else f, 2)
            except Exception:
                return 0.0

        c_df = pd.DataFrame([
            {"Metric": "Op. Margin %", "Ticker": run_a["ticker"], "Value": _pn(ra.get("operating_margin"))},
            {"Metric": "Op. Margin %", "Ticker": run_b["ticker"], "Value": _pn(rb.get("operating_margin"))},
            {"Metric": "Profit Margin %", "Ticker": run_a["ticker"], "Value": _pn(ra.get("profit_margin"))},
            {"Metric": "Profit Margin %", "Ticker": run_b["ticker"], "Value": _pn(rb.get("profit_margin"))},
            {"Metric": "Rev. Growth %", "Ticker": run_a["ticker"], "Value": _pn(ra.get("revenue_growth"))},
            {"Metric": "Rev. Growth %", "Ticker": run_b["ticker"], "Value": _pn(rb.get("revenue_growth"))},
            {"Metric": "1Y Return %", "Ticker": run_a["ticker"], "Value": round(float(pa.get("one_year_return_pct") or 0), 2)},
            {"Metric": "1Y Return %", "Ticker": run_b["ticker"], "Value": round(float(pb.get("one_year_return_pct") or 0), 2)},
        ])
        bar = alt.Chart(c_df).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
            x=alt.X("Metric:N", title="", axis=alt.Axis(labelAngle=0)),
            xOffset="Ticker:N",
            y=alt.Y("Value:Q", title="Percent (%)"),
            color=alt.Color("Ticker:N", scale=alt.Scale(range=[tokens["accent"], tokens["success"]])),
            tooltip=["Metric", "Ticker", "Value"],
        )
        st.altair_chart(style_altair_chart(bar, active_theme, height=260), use_container_width=True)

        with st.expander("Metric Guide (Plain Language)"):
            st.markdown(
                "- **P/E Ratio:** Price investors pay per unit of annual earnings.\n"
                "- **EPS:** Profit attributable to each share.\n"
                "- **Operating Margin:** Share of revenue retained as operating profit.\n"
                "- **Total Debt:** Total short- and long-term borrowings on the balance sheet."
            )


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 3: PORTFOLIO
# ══════════════════════════════════════════════════════════════════════════════
elif nav_page == NAV_ITEMS[2]:
    with st.form("add_holding_form", clear_on_submit=True):
        a1, a2, a3 = st.columns([3, 2, 1.2])
        with a1:
            new_sym = st.text_input("Stock ticker or name", placeholder="e.g., AAPL, INFY.NS")
        with a2:
            new_qty = st.number_input("Quantity", min_value=0.01, value=5.0, step=1.0)
        with a3:
            st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
            add_btn = st.form_submit_button("Add Holding", use_container_width=True, type="primary")
    if add_btn and new_sym and new_sym.strip():
        sym, _ = resolve_ticker_with_meta(new_sym.strip())
        st.session_state.portfolio_holdings.append({"ticker": sym, "quantity": float(new_qty)})
        st.rerun()

    for idx, h in enumerate(list(st.session_state.portfolio_holdings)):
        hc1, hc2, hc3 = st.columns([4, 2, 1])
        with hc1:
            st.write(f"**{h['ticker']}**")
        with hc2:
            st.write(f"Shares: `{h['quantity']}`")
        with hc3:
            if st.button("Remove", key=f"rm_{idx}", type="secondary"):
                st.session_state.portfolio_holdings.pop(idx)
                st.rerun()

    if st.session_state.portfolio_holdings and st.button("Analyze Portfolio", type="primary"):
        with st.spinner("Loading live portfolio data..."):
            st.session_state.portfolio_analysis = analyze_portfolio(st.session_state.portfolio_holdings, cached_fetch_financials)

    pa = st.session_state.get("portfolio_analysis")
    if pa and pa.get("positions"):
        cur_sym = "₹" if pa.get("currencies") == ["INR"] else ("$" if pa.get("currencies") == ["USD"] else "")
        p1, p2, p3, p4 = st.columns(4)
        for col, lbl, val in [
            (p1, "Total Value", f"{cur_sym}{pa['total_value']:,.2f}"),
            (p2, "Daily P&L", f"{cur_sym}{pa['total_daily_pnl']:+,.2f}"),
            (p3, "1Y Return", f"{pa['portfolio_return_pct']:+.2f}%" if pa.get("portfolio_return_pct") is not None else "N/A"),
            (p4, "Volatility (Ann.)", f"{pa['volatility_pct']:.1f}%" if pa.get("volatility_pct") is not None else "N/A"),
        ]:
            with col:
                st.markdown(f'<div class="aa-kpi"><div class="aa-kpi-label">{lbl}</div><div class="aa-kpi-value">{val}</div></div>', unsafe_allow_html=True)

        for rk in pa.get("risks", []):
            st.markdown(f'<div class="aa-banner-warn" style="margin-top:8px;">{rk}</div>', unsafe_allow_html=True)

        st.dataframe(pd.DataFrame(pa["positions"]), use_container_width=True, hide_index=True)

        c1, c2 = st.columns(2)
        with c1:
            pie = alt.Chart(pd.DataFrame(pa["positions"])).mark_arc(innerRadius=48).encode(
                theta="weight_pct:Q", color="ticker:N", tooltip=["ticker", "value", "weight_pct"],
            )
            st.altair_chart(style_altair_chart(pie, active_theme, height=240), use_container_width=True)
        with c2:
            sbar = alt.Chart(pd.DataFrame(pa["sector_allocation"])).mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4, color=tokens["accent"]).encode(
                y=alt.Y("sector:N", sort="-x", title=""),
                x=alt.X("weight_pct:Q", title="Weight (%)"),
                tooltip=["sector", "value", "weight_pct"],
            )
            st.altair_chart(style_altair_chart(sbar, active_theme, height=240), use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 4: WATCHLIST
# ══════════════════════════════════════════════════════════════════════════════
elif nav_page == NAV_ITEMS[3]:
    st.markdown('<div class="aa-section-title">Saved Companies</div>', unsafe_allow_html=True)
    with st.form("wl_add_form", clear_on_submit=True):
        wc1, wc2 = st.columns([4.5, 1.5])
        with wc1:
            wl_in = st.text_input("Add ticker", placeholder="e.g., MSFT, RELIANCE.NS", label_visibility="collapsed")
        with wc2:
            if st.form_submit_button("Add", use_container_width=True, type="primary") and wl_in and wl_in.strip():
                sym, _ = resolve_ticker_with_meta(wl_in.strip())
                if sym not in st.session_state.watchlist:
                    add_user_watchlist(user_id, sym)
                    st.session_state.watchlist.append(sym)
                st.rerun()

    if st.session_state.watchlist:
        wl_rows = []
        for sym in st.session_state.watchlist:
            d = cached_fetch_financials(sym)
            pr = d.get("price_summary") or {}
            det = d.get("company_details") or {}
            wl_rows.append({
                "Ticker": sym, "Company": det.get("name", "—"),
                "Price": pr.get("current_price", "N/A"),
                "Daily %": f"{pr['daily_change_pct']:+.2f}%" if pr.get("daily_change_pct") is not None else "N/A",
                "1Y Return": _fmt_pct(pr.get("one_year_return_pct")),
            })
        st.dataframe(pd.DataFrame(wl_rows), use_container_width=True, hide_index=True)

        wcols = st.columns(min(4, max(1, len(st.session_state.watchlist))))
        for i, sym in enumerate(list(st.session_state.watchlist)):
            with wcols[i % len(wcols)]:
                st.button(f"Analyze {sym}", key=f"wa_{sym}", use_container_width=True, type="secondary", on_click=_queue_run, args=(sym,))
                if st.button(f"Remove {sym}", key=f"wr_{sym}", use_container_width=True, type="secondary"):
                    remove_user_watchlist(user_id, sym)
                    st.session_state.watchlist.remove(sym)
                    st.rerun()
    else:
        st.info("Your watchlist is empty. Add a company above to start tracking it.")


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 5: RESEARCH HISTORY
# ══════════════════════════════════════════════════════════════════════════════
else:
    st.markdown('<div class="aa-section-title">Previous Reports</div>', unsafe_allow_html=True)
    filt = st.text_input("Filter reports", placeholder="Search ticker or company…")
    reports = [
        r for r in st.session_state.run_history
        if not filt or filt.lower() in r.get("ticker", "").lower() or filt.lower() in r.get("query", "").lower()
    ]
    if not reports:
        st.info("No saved reports yet for your account.")
    else:
        for r in reports[:15]:
            rc1, rc2, rc3, rc4 = st.columns([3.2, 1.0, 1.0, 1.0])
            with rc1:
                st.write(f"**{r['ticker']}** · {r.get('timestamp', '')}")
            with rc2:
                if st.button("Open", key=f"op_{r['id']}", use_container_width=True, type="secondary"):
                    st.session_state.active_run = r
                    st.session_state.nav_page = NAV_ITEMS[0]
                    st.rerun()
            with rc3:
                st.download_button("Excel", generate_report_excel(r), f"AlphaAgents_{r['ticker']}.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key=f"xl_{r['id']}", use_container_width=True)
            with rc4:
                if st.session_state.confirm_delete_id == r["id"]:
                    if st.button("Confirm?", key=f"cfd_{r['id']}", use_container_width=True, type="primary"):
                        delete_user_report(user_id, r["id"])
                        st.session_state.run_history = [x for x in st.session_state.run_history if x.get("id") != r["id"]]
                        st.session_state.confirm_delete_id = None
                        st.rerun()
                else:
                    if st.button("Delete", key=f"del_{r['id']}", use_container_width=True, type="secondary"):
                        st.session_state.confirm_delete_id = r["id"]
                        st.rerun()
