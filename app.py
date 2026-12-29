"""
AlphaAgents — Multi-Agent Equity Research Platform
Streamlit Dashboard (LangGraph · yFinance · Tavily · NewsAPI · Gemini)
"""

import json
import logging
import os
import sys
import time
from datetime import datetime
from typing import Dict, Any, List, Set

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
from src.utils.storage import (
    load_watchlist,
    save_watchlist,
    load_saved_history,
    save_history_record,
)
from src.utils.ui_theme import get_theme_css

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="AlphaAgents — AI Equity Research",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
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


# ── Constants ──────────────────────────────────────────────────────────────────
PIPELINE_STAGES = [
    ("orchestrator", "Orchestrator", "Orchestrator"),
    ("financial_data_agent", "Financial Data Agent", "Financials"),
    ("web_research_agent", "Web Research Agent", "Tavily"),
    ("news_agent", "News Agent", "NewsAPI"),
    ("bull_bear_synthesis", "Bull / Bear & Synthesis", "Bull vs Bear"),
    ("writer", "Writer Agent", "Writer"),
    ("critic", "Critic Agent", "Critic"),
]

SAMPLE_TICKERS = [
    ("INFY.NS", "Infosys"),
    ("AAPL", "Apple"),
    ("NVDA", "Nvidia"),
    ("TCS.NS", "TCS"),
]

PRESET_OPTIONS = {
    "Select a preset or type a ticker...": "",
    "Infosys (INFY.NS)": "INFY.NS",
    "TCS (TCS.NS)": "TCS.NS",
    "Reliance Industries (RELIANCE.NS)": "RELIANCE.NS",
    "Apple (AAPL)": "AAPL",
    "Nvidia (NVDA)": "NVDA",
    "Microsoft (MSFT)": "MSFT",
    "Alphabet (GOOGL)": "GOOGL",
}

NAV_SECTIONS = [
    "📊 Research Dashboard",
    "⚖️ Compare Two",
    "💼 Portfolio Analyzer",
    "⭐ Watchlist & History",
]

# ── Session state initialization ───────────────────────────────────────────────
if "theme" not in st.session_state:
    st.session_state.theme = "Dark"
if "nav_section" not in st.session_state:
    st.session_state.nav_section = NAV_SECTIONS[0]
if "query_input" not in st.session_state:
    st.session_state.query_input = ""
if "last_preset" not in st.session_state:
    st.session_state.last_preset = "Select a preset or type a ticker..."
if "validation_error" not in st.session_state:
    st.session_state.validation_error = ""
if "active_run" not in st.session_state:
    st.session_state.active_run = None
if "run_history" not in st.session_state:
    st.session_state.run_history = load_saved_history(limit=20)
if "watchlist" not in st.session_state:
    st.session_state.watchlist = load_watchlist()
if "portfolio_holdings" not in st.session_state:
    st.session_state.portfolio_holdings = [
        {"ticker": "INFY.NS", "quantity": 10.0},
        {"ticker": "TCS.NS", "quantity": 5.0},
    ]
if "qa_history" not in st.session_state:
    st.session_state.qa_history = {}
if "pending_auto_run" not in st.session_state:
    st.session_state.pending_auto_run = False
if "compare_results" not in st.session_state:
    st.session_state.compare_results = None
if "compare_ticker_a" not in st.session_state:
    st.session_state.compare_ticker_a = "INFY.NS"
if "compare_ticker_b" not in st.session_state:
    st.session_state.compare_ticker_b = "TCS.NS"
if "quick_lookup_result" not in st.session_state:
    st.session_state.quick_lookup_result = None
if "is_running" not in st.session_state:
    st.session_state.is_running = False

# Apply theme stylesheet
st.markdown(get_theme_css(st.session_state.theme), unsafe_allow_html=True)

# ── Formatting helpers ─────────────────────────────────────────────────────────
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


def _render_stepper_html(completed: Set[str], active: str = "") -> str:
    parts = []
    for idx, (key, _full, short_label) in enumerate(PIPELINE_STAGES):
        if key in completed:
            cls, icon = "step-done", "✓"
        elif key == active:
            cls, icon = "step-running", "◌"
        else:
            cls, icon = "step-pending", "○"
        parts.append(f'<div class="step-item {cls}"><span>{icon}</span><span>{short_label}</span></div>')
        if idx < len(PIPELINE_STAGES) - 1:
            parts.append('<span class="step-arrow">→</span>')
    return f'<div class="stepper-wrap">{"".join(parts)}</div>'


def _render_sidebar_nodes_html(completed: Set[str], timings: Dict[str, float] | None = None, active: str = "") -> str:
    timings = timings or {}
    rows = []
    for key, label, _short in PIPELINE_STAGES:
        if key in completed:
            dot_cls, icon = "node-dot-done", "✓"
        elif key == active:
            dot_cls, icon = "node-dot-run", "◌"
        else:
            dot_cls, icon = "node-dot-pending", "○"
        t_str = f"{timings[key]:.2f}s" if key in timings else ""
        rows.append(
            f'<div class="node-row">'
            f'<span class="node-left"><span class="{dot_cls}">{icon}</span><span class="node-label">{label}</span></span>'
            f'<span class="node-time">{t_str}</span>'
            f'</div>'
        )
    return "".join(rows)


def _health_badge_html(name: str, mode: str) -> str:
    m = (mode or "mock").lower()
    if m == "live":
        return f'<span class="health-badge hb-live">● {name}: Live</span>'
    if m == "failed":
        return f'<span class="health-badge hb-failed">▲ {name}: Fallback</span>'
    return f'<span class="health-badge hb-mock">◐ {name}: Mock/Template</span>'


def _workflow_footer_html() -> str:
    return (
        '<div class="workflow-footer">'
        'Pipeline:&nbsp; '
        '<span class="wf-pill">Orchestrator</span> → '
        '<span class="wf-pill">yFinance + Tavily + NewsAPI</span> → '
        '<span class="wf-pill">Bull vs Bear + Synthesis</span> → '
        '<span class="wf-pill">Writer (Gemini)</span> → '
        '<span class="wf-pill">Critic</span>'
        '</div>'
    )


def _validate_user_query(raw: str) -> str | None:
    cleaned = (raw or "").strip()
    if not cleaned:
        return "Please enter a company name or stock ticker (e.g., Infosys, Apple, INFY.NS, AAPL)."
    if len(cleaned) < 2:
        return "Input is too short. Please enter a valid company name or ticker symbol."
    if not any(ch.isalpha() for ch in cleaned):
        return "Please include alphabetic characters for a company name or ticker symbol."
    return None


def _queue_sample_run(ticker: str):
    st.session_state.query_input = ticker
    st.session_state.nav_section = NAV_SECTIONS[0]
    st.session_state.validation_error = ""
    st.session_state.pending_auto_run = True


def _run_pipeline(
    query: str,
    config: Dict[str, Any],
    on_stage=None,
) -> Dict[str, Any]:
    """
    Execute the multi-agent equity research pipeline with per-node timing,
    structured state sharing, and cached API fetchers.
    """
    start = time.time()
    completed: Set[str] = set()
    timings: Dict[str, float] = {}

    news_days = int(config.get("news_lookback_days", 7))
    report_depth = config.get("report_depth", "Deep-Dive Memo")
    risk_tone = config.get("risk_tone", "Balanced")
    ai_model = config.get("ai_model", "gemini-2.5-flash")
    enable_web = bool(config.get("enable_web", True))
    enable_news = bool(config.get("enable_news", True))
    enable_bull_bear = bool(config.get("enable_bull_bear", True))

    def _emit(done_node: str, next_node: str, sym: str, msg: str):
        completed.add(done_node)
        if on_stage:
            on_stage(set(completed), dict(timings), next_node, sym, msg)

    # 1. Orchestrator
    t0 = time.time()
    resolved_sym, res_method = resolve_ticker_with_meta(query)
    timings["orchestrator"] = round(time.time() - t0, 2)
    _emit("orchestrator", "financial_data_agent", resolved_sym, f"Resolved to {resolved_sym} — fetching yFinance data…")

    # 2. Financial Data Agent (cached)
    t0 = time.time()
    raw_fin = cached_fetch_financials(resolved_sym)
    if raw_fin.get("success"):
        ratios = raw_fin.get("ratios", {}) or {}
        labels = {
            "market_cap": "Market Cap", "pe_ratio": "P/E Ratio", "eps": "EPS",
            "pb_ratio": "P/B Ratio", "ev_ebitda": "EV/EBITDA",
            "total_revenue": "Total Revenue", "net_income": "Net Profit",
            "total_debt": "Total Debt", "debt_to_equity": "Debt-to-Equity",
            "profit_margin": "Profit Margin", "operating_margin": "Operating Margin",
            "revenue_growth": "Revenue Growth (YoY)", "ebitda_growth": "EBITDA Growth (YoY)",
            "dividend_yield": "Dividend Yield",
        }
        missing_metrics = [lbl for k, lbl in labels.items() if ratios.get(k) in (None, "", "N/A")]
        fin_result = {
            "ticker": resolved_sym,
            "success": True,
            "source_mode": raw_fin.get("source_mode", "live"),
            "source_reason": "",
            "missing_metrics": missing_metrics,
            "raw_data": raw_fin,
            "markdown": format_financial_report(raw_fin),
        }
    else:
        fin_result = {
            "ticker": resolved_sym,
            "success": False,
            "source_mode": "failed",
            "source_reason": raw_fin.get("error", "Unknown error"),
            "missing_metrics": ["All financial metrics unavailable"],
            "error": raw_fin.get("error"),
            "markdown": f"Error fetching {resolved_sym}: {raw_fin.get('error')}",
        }
    timings["financial_data_agent"] = round(time.time() - t0, 2)
    _emit("financial_data_agent", "web_research_agent", resolved_sym, f"Financials loaded — running Tavily research…")

    # 3. Web Research Agent (optional, cached)
    t0 = time.time()
    if enable_web:
        tavily_meta = cached_fetch_tavily(f"Perform market position analysis for {resolved_sym}", resolved_sym)
        tavily_results = tavily_meta.get("results", [])
        narrative_parts = ["### Web Research Findings: Competitor Analysis\n"]
        citations = []
        for idx, res in enumerate(tavily_results):
            title = res.get("title", "Article")
            url = res.get("url", "#")
            content = res.get("content", "")
            date = res.get("published_date", "2026-07-01")
            src_name = url.split("//")[-1].split("/")[0].replace("www.", "") if url and url != "#" else "Search Index"
            cite_tag = f"[[Source: {src_name}, {date}]]({url})" if url.startswith("http") else f"[Source: {src_name}, {date}]"
            citations.append({"index": idx + 1, "title": title, "source": src_name, "url": url, "date": date})
            narrative_parts.append(f"- {content} {cite_tag}")
        web_summary = "\n\n".join(narrative_parts) if tavily_results else "No competitive research located."
        web_result = {
            "success": bool(tavily_results),
            "source_mode": tavily_meta.get("source_mode", "mock"),
            "source_reason": tavily_meta.get("reason", ""),
            "summary": web_summary,
            "citations": citations,
            "raw_results": tavily_results,
            "word_count": len(web_summary.split()),
        }
    else:
        web_result = {
            "success": True,
            "source_mode": "mock",
            "source_reason": "Disabled in Advanced Settings",
            "summary": "Web Research Agent skipped by user configuration. [Source: User Config]",
            "citations": [],
            "raw_results": [],
            "word_count": 10,
        }
    timings["web_research_agent"] = round(time.time() - t0, 2)
    _emit("web_research_agent", "news_agent", resolved_sym, f"Scanning {news_days}-day NewsAPI headlines…")

    # 4. News Agent (optional, cached)
    t0 = time.time()
    if enable_news:
        news_meta = cached_fetch_news(resolved_sym, resolved_sym, days=news_days)
        articles = news_meta.get("articles", [])
        digest_parts = [f"### Recent News & Sentiment Analysis (Last {news_days} Days)"]
        structured_items = []
        for art in articles:
            title = art.get("title", "News Headline")
            desc = art.get("description", "No description available.")
            source = art.get("source", "Publisher")
            pub_time = art.get("published_at", "")
            date_str = pub_time[:10] if pub_time else "N/A"
            url = art.get("url", "#")
            relevance, sentiment = evaluate_relevance_and_sentiment(title, desc)
            structured_items.append({
                "title": title, "source": source, "date": date_str, "url": url,
                "description": desc, "relevance": relevance, "sentiment": sentiment,
            })
            cite_md = f"[[{source}, {date_str}]]({url})" if url.startswith("http") else f"[Source: {source}, {date_str}]"
            digest_parts.append(
                f"- **{title}** {cite_md}\n"
                f"  - *Impact Relevance*: **{relevance}** | *Sentiment*: **{sentiment}**\n"
                f"  - *Summary*: {desc}"
            )
        pos_c = sum(1 for it in structured_items if it["sentiment"] == "Positive")
        neg_c = sum(1 for it in structured_items if it["sentiment"] in ("Cautious", "Negative"))
        neu_c = sum(1 for it in structured_items if it["sentiment"] == "Neutral")
        tot = max(len(structured_items), 1)
        sent_score = round(((pos_c - neg_c) / tot) * 100)
        sent_label = "Positive" if sent_score >= 20 else ("Negative" if sent_score <= -20 else "Neutral")
        news_result = {
            "success": True,
            "source_mode": news_meta.get("source_mode", "mock"),
            "source_reason": news_meta.get("reason", ""),
            "lookback_days": news_days,
            "digest": "\n\n".join(digest_parts) if articles else f"No material news identified in the last {news_days} days.",
            "items": structured_items,
            "sentiment_summary": {
                "positive": pos_c, "negative": neg_c, "neutral": neu_c,
                "total": len(structured_items), "score": sent_score, "label": sent_label,
                "major_events_count": sum(1 for it in structured_items if it["relevance"] == "High"),
            },
            "major_events": [it for it in structured_items if it["relevance"] == "High"],
        }
    else:
        news_result = {
            "success": True,
            "source_mode": "mock",
            "source_reason": "Disabled in Advanced Settings",
            "lookback_days": news_days,
            "digest": "News Agent skipped by user configuration.",
            "items": [],
            "sentiment_summary": {"positive": 0, "negative": 0, "neutral": 0, "total": 0, "score": 0, "label": "Neutral", "major_events_count": 0},
            "major_events": [],
        }
    timings["news_agent"] = round(time.time() - t0, 2)
    _emit("news_agent", "bull_bear_synthesis", resolved_sym, "Running Bull vs Bear debate & synthesis…")

    # 5. Bull vs Bear & Synthesis
    t0 = time.time()
    if enable_bull_bear:
        bb_inputs = {
            "financial_data": fin_result,
            "web_research": [web_result],
            "news_data": news_result,
            "ai_model": ai_model,
            "risk_tone": risk_tone,
        }
        bull_res = run_bull_agent(bb_inputs)
        bear_res = run_bear_agent(bb_inputs)
        synth_res = run_synthesis_agent(bull_res, bear_res, bb_inputs)
    else:
        bull_res, bear_res, synth_res = {}, {}, {}
    timings["bull_bear_synthesis"] = round(time.time() - t0, 2)
    _emit("bull_bear_synthesis", "writer", resolved_sym, f"Synthesizing {report_depth} ({ai_model})…")

    # 6–7. Writer & Critic loop
    critic_feedback: List[str] = []
    critic_history: List[Dict[str, Any]] = []
    verdict = "REVISE"
    loop_count = 0
    writer_res: Dict[str, Any] = {}
    t_writer_total = 0.0
    t_critic_total = 0.0

    while loop_count < 2:
        t0 = time.time()
        writer_res = run_writer({
            "financial_data": fin_result,
            "web_research": [web_result],
            "news_data": news_result,
            "bull_case": bull_res,
            "bear_case": bear_res,
            "synthesis": synth_res,
            "critic_feedback": critic_feedback,
            "news_lookback_days": news_days,
            "report_depth": report_depth,
            "risk_tone": risk_tone,
            "ai_model": ai_model,
        })
        t_writer_total += time.time() - t0
        timings["writer"] = round(t_writer_total, 2)
        _emit("writer", "critic", resolved_sym, "Verifying sections, citations & data integrity…")

        t0 = time.time()
        critic_res = run_critic(writer_res["draft"], {
            "financial_data": fin_result,
            "web_research": [web_result],
            "news_data": news_result,
        })
        t_critic_total += time.time() - t0
        timings["critic"] = round(t_critic_total, 2)
        loop_count += 1
        verdict = critic_res["status"]
        critic_feedback.append(critic_res["feedback"])
        critic_history.append({
            "iteration": loop_count,
            "status": verdict,
            "feedback": critic_res["feedback"],
            "issues": critic_res.get("issues", []),
            "checks": critic_res.get("checks", []),
        })
        if verdict == "APPROVED":
            break

    _emit("critic", "", resolved_sym, f"Completed research memo for {resolved_sym}!")

    elapsed = round(time.time() - start, 2)
    state = {
        "query": query,
        "ticker": resolved_sym,
        "resolution_method": res_method,
        "financial_data": fin_result,
        "web_research": [web_result],
        "news_data": news_result,
        "bull_case": bull_res,
        "bear_case": bear_res,
        "synthesis": synth_res,
        "draft": writer_res.get("draft", ""),
        "references": writer_res.get("references", []),
        "llm_status": {
            "mode": writer_res.get("source_mode", "mock"),
            "reason": writer_res.get("source_reason", ""),
        },
        "critic_feedback": critic_feedback,
        "critic_verdict": verdict,
        "critic_history": critic_history,
        "node_timings": timings,
        "loop_count": loop_count,
    }
    return {
        "id": f"{resolved_sym}_{int(time.time() * 1000)}",
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "query": query,
        "ticker": resolved_sym,
        "resolution_method": res_method,
        "config": dict(config),
        "elapsed": elapsed,
        "state": state,
        "source_health": {
            "yFinance": fin_result.get("source_mode", "failed"),
            "Tavily": web_result.get("source_mode", "mock"),
            "NewsAPI": news_result.get("source_mode", "mock"),
            "Gemini": writer_res.get("source_mode", "mock"),
        },
        "source_reasons": {
            "yFinance": fin_result.get("source_reason", ""),
            "Tavily": web_result.get("source_reason", ""),
            "NewsAPI": news_result.get("source_reason", ""),
            "Gemini": writer_res.get("source_reason", ""),
        },
    }


def _save_run(record: Dict[str, Any]):
    st.session_state.run_history.insert(0, record)
    st.session_state.run_history = st.session_state.run_history[:20]
    save_history_record(record, limit=20)


# ══════════════════════════════════════════════════════════════════════════════
# SIDEBAR NAVIGATION & CONTROLS
# ══════════════════════════════════════════════════════════════════════════════
with st.sidebar:
    st.markdown("""
    <div style="text-align:center; padding: 4px 0 8px 0;">
        <div style="font-size:1.85rem; line-height:1;">📈</div>
        <div style="font-size:1.05rem; font-weight:700; margin-top:3px;">AlphaAgents <span style="color:#3b82f6; font-size:0.74rem;">v1.0</span></div>
        <div style="opacity:0.7; font-size:0.72rem;">AI Equity Research Platform</div>
    </div>
    """, unsafe_allow_html=True)

    # Light / Dark theme toggle
    theme_choice = st.radio(
        "Theme",
        ["Dark", "Light"],
        horizontal=True,
        index=0 if st.session_state.theme == "Dark" else 1,
        label_visibility="collapsed",
    )
    if theme_choice != st.session_state.theme:
        st.session_state.theme = theme_choice
        st.rerun()

    st.markdown('<div class="section-header" style="margin-top:8px;">Navigation</div>', unsafe_allow_html=True)
    nav = st.radio("Sections", NAV_SECTIONS, key="nav_section", label_visibility="collapsed")

    # Query inputs tailored to active section
    run_clicked = False
    compare_clicked = False
    query_text = ""

    if nav == NAV_SECTIONS[0]:
        st.markdown('<div class="section-header">Research Query</div>', unsafe_allow_html=True)
        selected_preset = st.selectbox(
            "Preset companies",
            list(PRESET_OPTIONS.keys()),
            index=0,
            label_visibility="collapsed",
        )
        if selected_preset != st.session_state.last_preset:
            st.session_state.last_preset = selected_preset
            if PRESET_OPTIONS[selected_preset]:
                st.session_state.query_input = PRESET_OPTIONS[selected_preset]
                st.session_state.validation_error = ""

        query_text = st.text_input(
            "Company or ticker",
            key="query_input",
            placeholder="e.g., Infosys, Apple, NVDA, TCS.NS",
            label_visibility="collapsed",
        )
        if query_text and query_text.strip():
            psym, pmeth = resolve_ticker_with_meta(query_text)
            if pmeth != "fallback":
                st.caption(f"🎯 Resolves to `{psym}` ({pmeth.replace('_', ' ')})")
        run_clicked = st.button("🚀  Run Research Workflow", use_container_width=True, type="primary")

    elif nav == NAV_SECTIONS[1]:
        st.markdown('<div class="section-header">Compare Tickers</div>', unsafe_allow_html=True)
        ticker_a = st.text_input("Company / Ticker A", key="compare_ticker_a", placeholder="e.g., INFY.NS")
        ticker_b = st.text_input("Company / Ticker B", key="compare_ticker_b", placeholder="e.g., TCS.NS")
        compare_clicked = st.button("⚖️  Run Comparison", use_container_width=True, type="primary")

    # ── Advanced Settings ──────────────────────────────────────────────────────
    with st.expander("⚙️ Advanced Settings", expanded=False):
        ai_model = st.selectbox(
            "AI Model",
            ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-1.5-flash", "Template Only"],
            index=0,
        )
        news_win = st.selectbox("News date range", ["7 days", "14 days", "30 days"], index=0)
        news_lookback_days = int(news_win.split()[0])
        report_depth = st.selectbox("Research depth", ["Deep-Dive Memo", "Brief Summary"], index=0)
        risk_tone = st.selectbox("Risk tone / horizon", ["Balanced", "Conservative", "Growth-Focused"], index=0)
        response_detail = st.selectbox("Chat detail level", ["Standard", "Concise", "Detailed"], index=0)

        st.caption("**Optional Agents**")
        enable_web = st.checkbox("Web Research (Tavily)", value=True)
        enable_news = st.checkbox("News & Sentiment (NewsAPI)", value=True)
        enable_bull_bear = st.checkbox("Bull vs Bear Synthesis", value=True)

        st.caption("**API Connection Status**")
        st.markdown(
            f"- Gemini: {'🟢 Configured' if os.getenv('GOOGLE_API_KEY') else '🟡 Not set'}\n"
            f"- Tavily: {'🟢 Configured' if os.getenv('TAVILY_API_KEY') else '🟡 Fallback'}\n"
            f"- NewsAPI: {'🟢 Configured' if os.getenv('NEWS_API_KEY') else '🟡 Fallback'}\n"
            f"- yFinance: 🟢 Public endpoint"
        )
        if st.button("🧹 Clear API Cache (1h TTL)", use_container_width=True, type="secondary"):
            cached_fetch_financials.clear()
            cached_fetch_history.clear()
            cached_fetch_tavily.clear()
            cached_fetch_news.clear()
            cached_quick_lookup.clear()
            st.success("Cache cleared.")

    run_config = {
        "ai_model": ai_model,
        "news_lookback_days": news_lookback_days,
        "report_depth": report_depth,
        "risk_tone": risk_tone,
        "response_detail": response_detail,
        "enable_web": enable_web,
        "enable_news": enable_news,
        "enable_bull_bear": enable_bull_bear,
    }

    # ── Live Agent Pipeline with Execution Timings ─────────────────────────────
    st.markdown('<div class="section-header">Agent Pipeline</div>', unsafe_allow_html=True)
    sidebar_nodes_placeholder = st.empty()
    active_timings = (
        (st.session_state.active_run.get("state") or {}).get("node_timings", {})
        if (nav == NAV_SECTIONS[0] and st.session_state.active_run)
        else {}
    )
    initial_completed: Set[str] = (
        {k for k, _, _ in PIPELINE_STAGES}
        if (nav == NAV_SECTIONS[0] and st.session_state.active_run)
        or (nav == NAV_SECTIONS[1] and st.session_state.compare_results)
        else set()
    )
    sidebar_nodes_placeholder.markdown(
        _render_sidebar_nodes_html(initial_completed, timings=active_timings), unsafe_allow_html=True
    )


# ══════════════════════════════════════════════════════════════════════════════
# HERO HEADER & GLOBAL QUICK LOOKUP BAR
# ══════════════════════════════════════════════════════════════════════════════
st.markdown("""
<div class="alpha-header">
    <h1>📈 AlphaAgents <span class="badge">v1.0</span></h1>
    <p>Multi-Agent Equity Research Platform — LangGraph · yFinance · Tavily · NewsAPI · Gemini</p>
</div>
""", unsafe_allow_html=True)

alt_theme_text = "#0f172a" if st.session_state.theme == "Light" else "#e2e8f0"
alt_grid = "#e2e8f0" if st.session_state.theme == "Light" else "#1e293b"

# Compact Quick Lookup bar
with st.form(key="quick_lookup_form", clear_on_submit=True):
    lk1, lk2 = st.columns([5.2, 0.8])
    with lk1:
        lookup_q = st.text_input(
            "🔍 Have a doubt? Search a financial term, metric, or question...",
            placeholder="e.g., What is EV/EBITDA? · Explain RSI-14 · What is Debt-to-Equity?",
        )
    with lk2:
        st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
        lookup_go = st.form_submit_button("Lookup", use_container_width=True)

if lookup_go and lookup_q and lookup_q.strip():
    q_clean = lookup_q.strip()
    active_ctx = st.session_state.active_run if nav == NAV_SECTIONS[0] else None
    with st.spinner("Searching…"):
        if active_ctx and is_company_related(q_clean, active_ctx):
            ans_text, ans_mode = answer_followup_question(q_clean, active_ctx, [])
            st.session_state.quick_lookup_result = {
                "query": q_clean,
                "answer": ans_text,
                "source_label": f"Grounded in {active_ctx['ticker']} report ({'Gemini Live' if ans_mode == 'live' else 'Local Fallback'})",
            }
        else:
            lk_res = cached_quick_lookup(q_clean)
            st.session_state.quick_lookup_result = {
                "query": q_clean,
                "answer": lk_res["answer"],
                "source_label": f"Tavily ({lk_res['tavily_mode']}) · Gemini ({lk_res['gemini_mode']}) · cached 1h",
            }

if st.session_state.quick_lookup_result:
    lk = st.session_state.quick_lookup_result
    c_card, c_close = st.columns([11, 1])
    with c_card:
        st.markdown(
            f'<div class="info-box" style="margin-bottom:4px;"><b>🔍 Quick Lookup:</b> {lk["query"]}</div>',
            unsafe_allow_html=True,
        )
        st.markdown(lk["answer"])
        st.caption(f"ℹ️ {lk['source_label']}")
    with c_close:
        if st.button("✕", key="dismiss_lk", help="Dismiss lookup", type="secondary"):
            st.session_state.quick_lookup_result = None
            st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 1: RESEARCH DASHBOARD (SINGLE STOCK)
# ══════════════════════════════════════════════════════════════════════════════
if nav == NAV_SECTIONS[0]:
    stepper_ph = st.empty()
    stepper_ph.markdown(_render_stepper_html(initial_completed), unsafe_allow_html=True)
    status_ph = st.empty()

    should_run = False
    if st.session_state.pending_auto_run:
        st.session_state.pending_auto_run = False
        should_run = True
    elif run_clicked:
        err = _validate_user_query(query_text)
        if err:
            st.session_state.validation_error = err
        else:
            st.session_state.validation_error = ""
            should_run = True

    if st.session_state.validation_error:
        st.markdown(f'<div class="warn-box">⚠️ {st.session_state.validation_error}</div>', unsafe_allow_html=True)

    if should_run and not st.session_state.is_running:
        st.session_state.is_running = True
        try:
            def _on_stage(done_set, timings_map, next_key, sym, msg):
                stepper_ph.markdown(_render_stepper_html(done_set, active=next_key), unsafe_allow_html=True)
                sidebar_nodes_placeholder.markdown(
                    _render_sidebar_nodes_html(done_set, timings=timings_map, active=next_key),
                    unsafe_allow_html=True,
                )
                status_ph.markdown(f'<div class="info-box">⚙️ &nbsp;<b>{msg}</b></div>', unsafe_allow_html=True)

            rec = _run_pipeline(query_text.strip(), run_config, on_stage=_on_stage)
            st.session_state.active_run = rec
            _save_run(rec)
        except Exception as exc:
            st.error(f"❌ Workflow error: {exc}")
            logging.exception("Workflow execution error")
        finally:
            st.session_state.is_running = False
        st.rerun()

    active_run = st.session_state.active_run
    if active_run is None:
        st.markdown("""
        <div class="welcome-card">
            <h2>👋 Welcome to AlphaAgents</h2>
            <p>
                Generate institutional-grade investment research featuring live fundamentals &amp; technicals,
                interactive 1D–5Y charts, Bull vs Bear debate synthesis, NewsAPI sentiment scoring,
                Critic-verified citations, and multi-format exports (MD, PDF, Excel, JSON).
            </p>
            <div style="color:#3b82f6; font-size:0.74rem; font-weight:700; text-transform:uppercase; letter-spacing:1px;">
                Quick Start — Click a sample company to analyze
            </div>
        </div>
        """, unsafe_allow_html=True)

        bcols = st.columns(len(SAMPLE_TICKERS))
        for col, (sym, name) in zip(bcols, SAMPLE_TICKERS):
            with col:
                st.button(
                    f"📊 {sym} · {name}",
                    key=f"qs_{sym}",
                    use_container_width=True,
                    type="secondary",
                    on_click=_queue_sample_run,
                    args=(sym,),
                )

        st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
        c1, c2, c3, c4 = st.columns(4)
        for col, lbl, val, sub in [
            (c1, "Agents", "8 Roles", "6 core + Bull/Bear synthesis"),
            (c2, "Data Sources", "4 Feeds", "yFinance · Tavily · NewsAPI · Gemini"),
            (c3, "Chart Ranges", "6 Views", "1D · 1W · 1M · 6M · 1Y · 5Y"),
            (c4, "Exports", "4 Formats", "PDF · Markdown · Excel · JSON"),
        ]:
            with col:
                st.markdown(f'<div class="metric-card"><div class="label">{lbl}</div><div class="value">{val}</div><div class="sub">{sub}</div></div>', unsafe_allow_html=True)
    else:
        state = active_run["state"]
        run_id = active_run["id"]
        ticker = active_run["ticker"]
        elapsed = active_run["elapsed"]
        cfg = active_run.get("config", {})
        health = active_run.get("source_health", {})
        reasons = active_run.get("source_reasons", {})

        fin_data = state.get("financial_data") or {}
        raw_fin = fin_data.get("raw_data") or {}
        details = raw_fin.get("company_details") or {}
        ratios = raw_fin.get("ratios") or {}
        price = raw_fin.get("price_summary") or {}
        tech = raw_fin.get("technicals") or {}
        missing_metrics = fin_data.get("missing_metrics") or []
        is_indian = ticker.upper().endswith((".NS", ".BO"))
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
        critic_history = state.get("critic_history") or []
        iterations = state.get("loop_count", 1)

        # Top completion strip + Watchlist toggle
        verdict_pill = f'<span class="pill-approved">✓ {verdict}</span>' if verdict == "APPROVED" else f'<span class="pill-revise">↺ {verdict}</span>'
        st_col1, st_col2 = st.columns([5, 1])
        with st_col1:
            status_ph.markdown(
                f'<div class="info-box" style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px;">'
                f'<span><b>{company_name} ({ticker})</b> · {details.get("sector", "N/A")} · '
                f'Updated: <b>{fetched_at}</b> · Runtime: <b>{elapsed:.2f}s</b></span>{verdict_pill}</div>',
                unsafe_allow_html=True,
            )
        with st_col2:
            in_wl = ticker.upper() in [w.upper() for w in st.session_state.watchlist]
            if st.button("⭐ Saved" if in_wl else "☆ Watchlist", key=f"wl_tog_{run_id}", use_container_width=True, type="secondary"):
                if in_wl:
                    st.session_state.watchlist = [w for w in st.session_state.watchlist if w.upper() != ticker.upper()]
                else:
                    st.session_state.watchlist.append(ticker.upper())
                save_watchlist(st.session_state.watchlist)
                st.rerun()

        # Data Source Health Badges
        badges_html = "".join(_health_badge_html(s, health.get(s, "mock")) for s in ("yFinance", "Tavily", "NewsAPI", "Gemini"))
        st.markdown(f'<div class="health-row">{badges_html}</div>', unsafe_allow_html=True)

        # KPI Row 1: Price & Core Valuation
        st.markdown('<div class="section-header">Market &amp; Valuation Snapshot</div>', unsafe_allow_html=True)
        d_chg = price.get("daily_change")
        d_pct = price.get("daily_change_pct")
        delta_html = ""
        if d_chg is not None and d_pct is not None:
            cls = "delta-pos" if d_chg >= 0 else "delta-neg"
            sign = "+" if d_chg >= 0 else ""
            delta_html = f'<span class="{cls}">{sign}{d_chg:.2f} ({sign}{d_pct:.2f}%) today</span>'
        else:
            delta_html = f'1Y: {_fmt_pct(price.get("one_year_return_pct"))}'

        low_52w = _fmt_currency(price.get("fifty_two_week_low"), is_indian)
        high_52w = _fmt_currency(price.get("fifty_two_week_high"), is_indian)
        k1, k2, k3, k4 = st.columns(4)
        for col, lbl, val, sub in [
            (k1, "Current Price", _fmt_currency(price.get("current_price"), is_indian), delta_html),
            (k2, "Market Cap", _fmt_currency(ratios.get("market_cap"), is_indian), f"1Y Return: {_fmt_pct(price.get('one_year_return_pct'))}"),
            (k3, "P/E Ratio / EPS", _fmt_ratio(ratios.get("pe_ratio")), f"EPS: {_fmt_currency(ratios.get('eps'), is_indian)}"),
            (k4, "52W Range", f"{low_52w} – {high_52w}" if low_52w != "N/A" else "N/A", f"P/B: {_fmt_ratio(ratios.get('pb_ratio'))}"),
        ]:
            with col:
                st.markdown(f'<div class="metric-card"><div class="label">{lbl}</div><div class="value">{val}</div><div class="sub">{sub}</div></div>', unsafe_allow_html=True)

        # KPI Row 2: Fundamentals
        st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
        f1, f2, f3, f4 = st.columns(4)
        for col, lbl, val, sub in [
            (f1, "Total Revenue", _fmt_currency(ratios.get("total_revenue"), is_indian), f"YoY Growth: {_fmt_pct(ratios.get('revenue_growth'))}"),
            (f2, "Net Profit", _fmt_currency(ratios.get("net_income"), is_indian), f"Profit Margin: {_fmt_pct(ratios.get('profit_margin'))}"),
            (f3, "Total Debt", _fmt_currency(ratios.get("total_debt"), is_indian), f"Debt/Equity: {_fmt_ratio(ratios.get('debt_to_equity'))}"),
            (f4, "Dividend Yield", _fmt_pct(ratios.get("dividend_yield")), f"Op. Margin: {_fmt_pct(ratios.get('operating_margin'))}"),
        ]:
            with col:
                st.markdown(f'<div class="metric-card"><div class="label">{lbl}</div><div class="value">{val}</div><div class="sub">{sub}</div></div>', unsafe_allow_html=True)

        if missing_metrics:
            st.markdown(
                f'<div class="warn-box" style="margin-top:10px;">⚠️ <b>Missing/N/A Metrics (not fabricated):</b> {", ".join(missing_metrics)}</div>',
                unsafe_allow_html=True,
            )

        # Interactive Historical Chart (1D, 1W, 1M, 6M, 1Y, 5Y) + Technical Indicators
        ch_hdr, ch_ctrl = st.columns([3, 3])
        with ch_hdr:
            st.markdown('<div class="section-header">Interactive Price Chart &amp; Technicals</div>', unsafe_allow_html=True)
        with ch_ctrl:
            tf = st.radio("Timeframe", ["1D", "1W", "1M", "6M", "1Y", "5Y"], index=4, horizontal=True, key=f"tf_{run_id}", label_visibility="collapsed")

        hist_res = cached_fetch_history(ticker, tf) if fin_data.get("success") else {"records": []}
        records = hist_res.get("records") or raw_fin.get("price_history") or []
        if records:
            df_p = pd.DataFrame(records)
            df_p["close"] = pd.to_numeric(df_p["close"], errors="coerce")
            df_p = df_p.dropna(subset=["close"])
            if not df_p.empty:
                chart = (
                    alt.Chart(df_p)
                    .mark_area(
                        line={"color": "#3b82f6", "width": 2},
                        color=alt.Gradient(
                            gradient="linear",
                            stops=[
                                alt.GradientStop(color="rgba(59,130,246,0.35)", offset=0),
                                alt.GradientStop(color="rgba(59,130,246,0.02)", offset=1),
                            ],
                            x1=1, x2=1, y1=1, y2=0,
                        ),
                    )
                    .encode(
                        x=alt.X("date:N", title="", axis=alt.Axis(labelAngle=-30, labelColor=alt_theme_text, labelLimit=80)),
                        y=alt.Y("close:Q", title="Price", scale=alt.Scale(zero=False), axis=alt.Axis(labelColor=alt_theme_text, gridColor=alt_grid)),
                        tooltip=["date:N", alt.Tooltip("close:Q", format=",.2f"), alt.Tooltip("high:Q", format=",.2f"), alt.Tooltip("low:Q", format=",.2f")],
                    )
                    .properties(height=260)
                    .configure_view(strokeOpacity=0)
                    .interactive()
                )
                st.altair_chart(chart, use_container_width=True)
        else:
            st.info(f"Historical price series unavailable for {ticker} ({tf}).")

        if tech.get("available"):
            t1, t2, t3, t4, t5 = st.columns(5)
            for col, lbl, val in [
                (t1, "SMA-20", tech.get("sma_20", "N/A")),
                (t2, "SMA-50", tech.get("sma_50", "N/A")),
                (t3, "RSI-14", tech.get("rsi_14", "N/A")),
                (t4, "Volatility (Ann.)", f"{tech['volatility_pct']:.1f}%" if tech.get("volatility_pct") is not None else "N/A"),
                (t5, "Trend Signal", tech.get("signal", "N/A")),
            ]:
                with col:
                    st.markdown(f'<div class="metric-card" style="padding:9px;"><div class="label">{lbl}</div><div class="value" style="font-size:1.05rem;">{val}</div></div>', unsafe_allow_html=True)

        # Tabbed Intelligence Views
        st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
        t_memo, t_bb, t_news, t_critic = st.tabs([
            "📄 Investment Report",
            "🐂 Bull vs 🐻 Bear",
            f"📰 News & Sentiment ({len(news_items)})",
            f"📋 Critic & Timings ({iterations} pass)",
        ])

        with t_memo:
            if draft:
                e1, e2, e3, e4 = st.columns(4)
                with e1:
                    st.download_button("⬇️ Markdown (.md)", draft, f"AlphaAgents_{ticker}_memo.md", "text/markdown", use_container_width=True)
                with e2:
                    pdf_bytes = generate_memo_pdf(draft, title=f"AlphaAgents Memo - {company_name} ({ticker})")
                    st.download_button("📄 PDF (.pdf)", pdf_bytes, f"AlphaAgents_{ticker}_memo.pdf", "application/pdf", use_container_width=True)
                with e3:
                    xlsx_bytes = generate_report_excel(active_run)
                    st.download_button("📊 Excel (.xlsx)", xlsx_bytes, f"AlphaAgents_{ticker}_report.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)
                with e4:
                    raw_payload = {
                        "ticker": ticker, "fetched_at": fetched_at, "config": cfg,
                        "source_health": health, "financials": {k: v for k, v in raw_fin.items() if k != "price_history"},
                        "missing_metrics": missing_metrics, "web_research": state.get("web_research", []),
                        "news_data": news_data, "bull_case": bull_case, "bear_case": bear_case,
                        "synthesis": synthesis, "critic_history": critic_history,
                    }
                    st.download_button("🧾 JSON (.json)", json.dumps(raw_payload, indent=2, default=str), f"AlphaAgents_{ticker}_raw.json", "application/json", use_container_width=True)

                st.markdown('<div class="memo-container">', unsafe_allow_html=True)
                st.markdown(draft)
                st.markdown('</div>', unsafe_allow_html=True)
            else:
                st.warning("No draft generated.")

        with t_bb:
            if bull_case or bear_case:
                bc1, bc2 = st.columns(2)
                with bc1:
                    st.markdown(f'<div class="bull-card"><h4 style="margin:0 0 8px 0; color:#10b981;">🐂 Bull Case (Score: {bull_case.get("score", "N/A")}/100)</h4></div>', unsafe_allow_html=True)
                    for p in bull_case.get("points", []):
                        st.markdown(f"- {p}")
                with bc2:
                    st.markdown(f'<div class="bear-card"><h4 style="margin:0 0 8px 0; color:#ef4444;">🐻 Bear Case (Score: {bear_case.get("score", "N/A")}/100)</h4></div>', unsafe_allow_html=True)
                    for p in bear_case.get("points", []):
                        st.markdown(f"- {p}")

                st.markdown('<div class="section-header">Balanced Synthesis Thesis</div>', unsafe_allow_html=True)
                st.markdown(f'<div class="info-box"><b>Stance: {synthesis.get("stance", "Balanced / Neutral")}</b><br/>{synthesis.get("summary", "")}</div>', unsafe_allow_html=True)
            else:
                st.info("Bull vs Bear analysis was disabled in Advanced Settings.")

        with t_news:
            if sent_sum:
                s1, s2, s3, s4 = st.columns(4)
                for col, lbl, val in [
                    (s1, "Sentiment Label", sent_sum.get("label", "Neutral")),
                    (s2, "Sentiment Score", f"{sent_sum.get('score', 0):+d} / 100"),
                    (s3, "Positive / Negative / Neutral", f"{sent_sum.get('positive',0)} / {sent_sum.get('negative',0)} / {sent_sum.get('neutral',0)}"),
                    (s4, "High-Impact Events", str(sent_sum.get("major_events_count", 0))),
                ]:
                    with col:
                        st.markdown(f'<div class="metric-card"><div class="label">{lbl}</div><div class="value" style="font-size:1.1rem;">{val}</div></div>', unsafe_allow_html=True)

                df_sent = pd.DataFrame([
                    {"Sentiment": "Positive", "Count": sent_sum.get("positive", 0), "Color": "#10b981"},
                    {"Sentiment": "Neutral", "Count": sent_sum.get("neutral", 0), "Color": "#94a3b8"},
                    {"Sentiment": "Negative", "Count": sent_sum.get("negative", 0), "Color": "#ef4444"},
                ])
                sent_chart = (
                    alt.Chart(df_sent)
                    .mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
                    .encode(
                        x=alt.X("Sentiment:N", axis=alt.Axis(labelAngle=0, labelColor=alt_theme_text)),
                        y=alt.Y("Count:Q", axis=alt.Axis(labelColor=alt_theme_text, gridColor=alt_grid)),
                        color=alt.Color("Color:N", scale=None),
                        tooltip=["Sentiment", "Count"],
                    )
                    .properties(height=160)
                    .configure_view(strokeOpacity=0)
                )
                st.altair_chart(sent_chart, use_container_width=True)

            for it in news_items:
                sent_raw = it.get("sentiment", "Neutral")
                disp_sent = "Negative" if sent_raw == "Cautious" else sent_raw
                badge = "🟢" if disp_sent == "Positive" else ("🔴" if disp_sent == "Negative" else "⚪")
                url = it.get("url", "#")
                title_md = f"[{it.get('title')}]({url})" if str(url).startswith("http") else it.get("title")
                st.markdown(f"{badge} **{title_md}** — *{it.get('source')} · {it.get('date')} · Impact: {it.get('relevance')} · {disp_sent}*")
                if it.get("description"):
                    st.caption(it["description"])

        with t_critic:
            for entry in critic_history:
                st.markdown(f"**Pass {entry.get('iteration', 1)} — `{entry.get('status')}`**")
                for chk in entry.get("checks", []):
                    st.markdown(f"- {'✅' if chk.get('passed') else '❌'} **{chk.get('name')}**: {chk.get('detail')}")
            timings = state.get("node_timings") or {}
            if timings:
                st.markdown("**Agent Execution Timings (seconds)**")
                st.dataframe(
                    pd.DataFrame([{"Agent": k, "Seconds": v} for k, v in timings.items()]),
                    hide_index=True,
                    use_container_width=True,
                )

        # Grounded AI Follow-Up Chat
        st.markdown(f'<div class="section-header" style="margin-top:20px;">💬 AI Financial Research Chat — {ticker}</div>', unsafe_allow_html=True)
        qa_key = f"{ticker}::{run_id}"
        chat_log = st.session_state.qa_history.setdefault(qa_key, [])
        for msg in chat_log:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
                if msg["role"] == "assistant" and msg.get("mode"):
                    st.caption(f"Grounded source: {'Gemini Live' if msg['mode'] == 'live' else 'Report Data Fallback'}")

        with st.form(key=f"qa_form_{run_id}", clear_on_submit=True):
            qc1, qc2 = st.columns([5.2, 0.8])
            with qc1:
                fq = st.text_input("Follow-up", placeholder=f"Ask about {ticker}'s valuation, risks, news, or financial terms…", label_visibility="collapsed")
            with qc2:
                ask_go = st.form_submit_button("Ask", use_container_width=True)
        if ask_go and fq and fq.strip():
            chat_log.append({"role": "user", "content": fq.strip()})
            with st.spinner(f"Answering from {ticker}'s collected data…"):
                ans, amode = answer_followup_question(fq.strip(), active_run, chat_log)
            chat_log.append({"role": "assistant", "content": ans, "mode": amode})
            st.rerun()

    st.markdown(_workflow_footer_html(), unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 2: ADVANCED STOCK COMPARISON
# ══════════════════════════════════════════════════════════════════════════════
elif nav == NAV_SECTIONS[1]:
    if compare_clicked:
        if _validate_user_query(ticker_a) or _validate_user_query(ticker_b):
            st.markdown('<div class="warn-box">⚠️ Please enter two valid company names or tickers.</div>', unsafe_allow_html=True)
        else:
            with st.spinner(f"Comparing {ticker_a} vs {ticker_b}…"):
                ra = _run_pipeline(ticker_a.strip(), run_config)
                rb = _run_pipeline(ticker_b.strip(), run_config)
                st.session_state.compare_results = (ra, rb)
                _save_run(rb)
                _save_run(ra)
                st.rerun()

    cmp = st.session_state.compare_results
    if not cmp:
        st.markdown("""
        <div class="welcome-card">
            <h2>⚖️ Advanced Stock Comparison</h2>
            <p>Enter two companies or tickers in the sidebar and click <b>Run Comparison</b> for side-by-side valuation tables, comparative charts, strengths/weaknesses, plain-language metric explanations, and an AI summary.</p>
        </div>""", unsafe_allow_html=True)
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
            ("Company", (fa.get("company_details") or {}).get("name", run_a["ticker"]), (fb.get("company_details") or {}).get("name", run_b["ticker"])),
            ("Current Price", _fmt_currency(pa.get("current_price"), ina), _fmt_currency(pb.get("current_price"), inb)),
            ("Market Cap", _fmt_currency(ra.get("market_cap"), ina), _fmt_currency(rb.get("market_cap"), inb)),
            ("Total Revenue", _fmt_currency(ra.get("total_revenue"), ina), _fmt_currency(rb.get("total_revenue"), inb)),
            ("Net Profit", _fmt_currency(ra.get("net_income"), ina), _fmt_currency(rb.get("net_income"), inb)),
            ("EPS", _fmt_currency(ra.get("eps"), ina), _fmt_currency(rb.get("eps"), inb)),
            ("P/E Ratio", _fmt_ratio(ra.get("pe_ratio")), _fmt_ratio(rb.get("pe_ratio"))),
            ("Price-to-Book", _fmt_ratio(ra.get("pb_ratio")), _fmt_ratio(rb.get("pb_ratio"))),
            ("Total Debt", _fmt_currency(ra.get("total_debt"), ina), _fmt_currency(rb.get("total_debt"), inb)),
            ("Operating Margin", _fmt_pct(ra.get("operating_margin")), _fmt_pct(rb.get("operating_margin"))),
            ("Profit Margin", _fmt_pct(ra.get("profit_margin")), _fmt_pct(rb.get("profit_margin"))),
            ("Revenue Growth (YoY)", _fmt_pct(ra.get("revenue_growth")), _fmt_pct(rb.get("revenue_growth"))),
            ("Dividend Yield", _fmt_pct(ra.get("dividend_yield")), _fmt_pct(rb.get("dividend_yield"))),
            ("1-Year Return", _fmt_pct(pa.get("one_year_return_pct")), _fmt_pct(pb.get("one_year_return_pct"))),
            ("Bull/Bear Stance", (sa.get("synthesis") or {}).get("stance", "N/A"), (sb.get("synthesis") or {}).get("stance", "N/A")),
            ("Sentiment Score", f"{(sa.get('news_data') or {}).get('sentiment_summary', {}).get('score', 0):+d}", f"{(sb.get('news_data') or {}).get('sentiment_summary', {}).get('score', 0):+d}"),
        ]
        st.markdown('<div class="section-header">Side-by-Side Comparison Matrix</div>', unsafe_allow_html=True)
        st.dataframe(pd.DataFrame(rows, columns=["Metric", run_a["ticker"], run_b["ticker"]]), use_container_width=True, hide_index=True)

        # Comparative Altair Charts (Margins & Growth / Returns)
        def _pct_num(v):
            try:
                f = float(v)
                return round(f * 100 if -1 <= f <= 1 else f, 2)
            except Exception:
                return 0.0

        chart_rows = [
            {"Metric": "Operating Margin %", "Ticker": run_a["ticker"], "Value": _pct_num(ra.get("operating_margin"))},
            {"Metric": "Operating Margin %", "Ticker": run_b["ticker"], "Value": _pct_num(rb.get("operating_margin"))},
            {"Metric": "Profit Margin %", "Ticker": run_a["ticker"], "Value": _pct_num(ra.get("profit_margin"))},
            {"Metric": "Profit Margin %", "Ticker": run_b["ticker"], "Value": _pct_num(rb.get("profit_margin"))},
            {"Metric": "Revenue Growth %", "Ticker": run_a["ticker"], "Value": _pct_num(ra.get("revenue_growth"))},
            {"Metric": "Revenue Growth %", "Ticker": run_b["ticker"], "Value": _pct_num(rb.get("revenue_growth"))},
            {"Metric": "1Y Return %", "Ticker": run_a["ticker"], "Value": round(float(pa.get("one_year_return_pct") or 0), 2)},
            {"Metric": "1Y Return %", "Ticker": run_b["ticker"], "Value": round(float(pb.get("one_year_return_pct") or 0), 2)},
        ]
        cmp_chart = (
            alt.Chart(pd.DataFrame(chart_rows))
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(
                x=alt.X("Metric:N", axis=alt.Axis(labelAngle=0, labelColor=alt_theme_text)),
                xOffset="Ticker:N",
                y=alt.Y("Value:Q", title="Percent (%)", axis=alt.Axis(labelColor=alt_theme_text, gridColor=alt_grid)),
                color=alt.Color("Ticker:N", scale=alt.Scale(range=["#3b82f6", "#10b981"])),
                tooltip=["Metric", "Ticker", "Value"],
            )
            .properties(height=250)
            .configure_view(strokeOpacity=0)
        )
        st.altair_chart(cmp_chart, use_container_width=True)

        # Strengths & Weaknesses
        sw1, sw2 = st.columns(2)
        with sw1:
            st.markdown(f"**{run_a['ticker']} — Strengths & Risks**")
            for p in ((sa.get("bull_case") or {}).get("points") or [])[:2]:
                st.markdown(f"- 🟢 {p}")
            for p in ((sa.get("bear_case") or {}).get("points") or [])[:2]:
                st.markdown(f"- 🔴 {p}")
        with sw2:
            st.markdown(f"**{run_b['ticker']} — Strengths & Risks**")
            for p in ((sb.get("bull_case") or {}).get("points") or [])[:2]:
                st.markdown(f"- 🟢 {p}")
            for p in ((sb.get("bear_case") or {}).get("points") or [])[:2]:
                st.markdown(f"- 🔴 {p}")

        st.markdown(
            f'<div class="info-box"><b>Comparison Summary:</b> '
            f'<b>{run_a["ticker"]}</b> holds a <b>{(sa.get("synthesis") or {}).get("stance", "Balanced")}</b> stance '
            f'vs <b>{(sb.get("synthesis") or {}).get("stance", "Balanced")}</b> for <b>{run_b["ticker"]}</b>. '
            f'Compare trailing P/E ({_fmt_ratio(ra.get("pe_ratio"))} vs {_fmt_ratio(rb.get("pe_ratio"))}) alongside '
            f'revenue growth ({_fmt_pct(ra.get("revenue_growth"))} vs {_fmt_pct(rb.get("revenue_growth"))}) '
            f'and operating margins ({_fmt_pct(ra.get("operating_margin"))} vs {_fmt_pct(rb.get("operating_margin"))}).</div>',
            unsafe_allow_html=True,
        )

        with st.expander("📖 Plain-Language Metric Guide"):
            st.markdown(
                "- **P/E Ratio:** How much investors pay for each unit of annual earnings (lower often implies cheaper valuation).\n"
                "- **EPS (Earnings Per Share):** Company profit allocated to each share of stock.\n"
                "- **Operating Margin:** Percentage of revenue kept as profit before interest and taxes.\n"
                "- **Price-to-Book (P/B):** Stock price compared to accounting net asset value per share.\n"
                "- **Dividend Yield:** Annual dividend payout as a percentage of the current share price."
            )

    st.markdown(_workflow_footer_html(), unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 3: PORTFOLIO ANALYZER
# ══════════════════════════════════════════════════════════════════════════════
elif nav == NAV_SECTIONS[2]:
    st.markdown('<div class="section-header">Portfolio Holdings Editor</div>', unsafe_allow_html=True)
    with st.form("add_holding_form", clear_on_submit=True):
        ac1, ac2, ac3 = st.columns([3, 2, 1.2])
        with ac1:
            new_sym = st.text_input("Stock ticker / name", placeholder="e.g., AAPL, INFY.NS, MSFT")
        with ac2:
            new_qty = st.number_input("Quantity (shares)", min_value=0.01, value=5.0, step=1.0)
        with ac3:
            st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
            add_btn = st.form_submit_button("➕ Add", use_container_width=True)
    if add_btn and new_sym and new_sym.strip():
        resolved, _ = resolve_ticker_with_meta(new_sym.strip())
        st.session_state.portfolio_holdings.append({"ticker": resolved, "quantity": float(new_qty)})
        st.rerun()

    # Show current editable holdings list with remove buttons
    if st.session_state.portfolio_holdings:
        for idx, h in enumerate(list(st.session_state.portfolio_holdings)):
            hc1, hc2, hc3 = st.columns([4, 2, 1])
            with hc1:
                st.write(f"**{h['ticker']}**")
            with hc2:
                st.write(f"Qty: `{h['quantity']}`")
            with hc3:
                if st.button("Remove", key=f"rm_hold_{idx}", type="secondary"):
                    st.session_state.portfolio_holdings.pop(idx)
                    st.rerun()

        if st.button("📊 Analyze Portfolio", type="primary"):
            with st.spinner("Fetching live yFinance data for holdings…"):
                st.session_state.portfolio_analysis = analyze_portfolio(
                    st.session_state.portfolio_holdings, cached_fetch_financials
                )

    pa = st.session_state.get("portfolio_analysis")
    if pa:
        if pa.get("errors"):
            st.warning("Some tickers could not be loaded: " + "; ".join(pa["errors"]))
        if pa.get("positions"):
            pk1, pk2, pk3, pk4 = st.columns(4)
            cur_sym = "₹" if pa.get("currencies") == ["INR"] else ("$" if pa.get("currencies") == ["USD"] else "")
            for col, lbl, val in [
                (pk1, "Total Value", f"{cur_sym}{pa['total_value']:,.2f}"),
                (pk2, "Daily P&L", f"{cur_sym}{pa['total_daily_pnl']:+,.2f}"),
                (pk3, "1Y Portfolio Return", f"{pa['portfolio_return_pct']:+.2f}%" if pa.get("portfolio_return_pct") is not None else "N/A"),
                (pk4, "Annualized Volatility", f"{pa['volatility_pct']:.1f}%" if pa.get("volatility_pct") is not None else "N/A"),
            ]:
                with col:
                    st.markdown(f'<div class="metric-card"><div class="label">{lbl}</div><div class="value">{val}</div></div>', unsafe_allow_html=True)

            if pa.get("risks"):
                for rk in pa["risks"]:
                    st.markdown(f'<div class="warn-box" style="margin-top:8px;">⚠️ {rk}</div>', unsafe_allow_html=True)

            st.markdown('<div class="section-header">Holdings Breakdown</div>', unsafe_allow_html=True)
            st.dataframe(pd.DataFrame(pa["positions"]), use_container_width=True, hide_index=True)

            ch1, ch2 = st.columns(2)
            with ch1:
                st.markdown('<div class="section-header">Stock Allocation</div>', unsafe_allow_html=True)
                stock_pie = (
                    alt.Chart(pd.DataFrame(pa["positions"]))
                    .mark_arc(innerRadius=50)
                    .encode(
                        theta=alt.Theta("weight_pct:Q"),
                        color=alt.Color("ticker:N"),
                        tooltip=["ticker", "value", "weight_pct"],
                    )
                    .properties(height=240)
                )
                st.altair_chart(stock_pie, use_container_width=True)
            with ch2:
                st.markdown('<div class="section-header">Sector Allocation</div>', unsafe_allow_html=True)
                sec_bar = (
                    alt.Chart(pd.DataFrame(pa["sector_allocation"]))
                    .mark_bar(cornerRadiusTopRight=5, cornerRadiusBottomRight=5, color="#3b82f6")
                    .encode(
                        y=alt.Y("sector:N", sort="-x", title="", axis=alt.Axis(labelColor=alt_theme_text)),
                        x=alt.X("weight_pct:Q", title="Weight (%)", axis=alt.Axis(labelColor=alt_theme_text, gridColor=alt_grid)),
                        tooltip=["sector", "value", "weight_pct"],
                    )
                    .properties(height=240)
                    .configure_view(strokeOpacity=0)
                )
                st.altair_chart(sec_bar, use_container_width=True)

            if pa.get("history_curve"):
                st.markdown('<div class="section-header">Historical Portfolio Value</div>', unsafe_allow_html=True)
                df_curve = pd.DataFrame(pa["history_curve"])
                p_chart = (
                    alt.Chart(df_curve)
                    .mark_line(color="#10b981", strokeWidth=2)
                    .encode(
                        x=alt.X("date:N", title="", axis=alt.Axis(labelAngle=-30, labelColor=alt_theme_text, labelLimit=80)),
                        y=alt.Y("value:Q", scale=alt.Scale(zero=False), axis=alt.Axis(labelColor=alt_theme_text, gridColor=alt_grid)),
                        tooltip=["date", alt.Tooltip("value:Q", format=",.2f")],
                    )
                    .properties(height=220)
                    .configure_view(strokeOpacity=0)
                    .interactive()
                )
                st.altair_chart(p_chart, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 4: WATCHLIST & RESEARCH HISTORY
# ══════════════════════════════════════════════════════════════════════════════
else:
    st.markdown('<div class="section-header">⭐ Saved Watchlist</div>', unsafe_allow_html=True)
    with st.form("add_wl_form", clear_on_submit=True):
        wc1, wc2 = st.columns([4.5, 1.5])
        with wc1:
            wl_in = st.text_input("Add ticker or company to watchlist", placeholder="e.g., MSFT, RELIANCE.NS")
        with wc2:
            st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
            wl_add = st.form_submit_button("➕ Save", use_container_width=True)
    if wl_add and wl_in and wl_in.strip():
        sym, _ = resolve_ticker_with_meta(wl_in.strip())
        if sym not in st.session_state.watchlist:
            st.session_state.watchlist.append(sym)
            save_watchlist(st.session_state.watchlist)
        st.rerun()

    if st.session_state.watchlist:
        wl_rows = []
        for sym in st.session_state.watchlist:
            d = cached_fetch_financials(sym)
            pr = d.get("price_summary") or {}
            det = d.get("company_details") or {}
            wl_rows.append({
                "Ticker": sym,
                "Company": det.get("name", "—"),
                "Price": pr.get("current_price", "N/A"),
                "Daily %": f"{pr['daily_change_pct']:+.2f}%" if pr.get("daily_change_pct") is not None else "N/A",
                "1Y Return": _fmt_pct(pr.get("one_year_return_pct")),
            })
        st.dataframe(pd.DataFrame(wl_rows), use_container_width=True, hide_index=True)

        wl_cols = st.columns(min(4, max(1, len(st.session_state.watchlist))))
        for i, sym in enumerate(list(st.session_state.watchlist)):
            with wl_cols[i % len(wl_cols)]:
                if st.button(f"Analyze {sym}", key=f"wl_go_{sym}", use_container_width=True, type="secondary"):
                    _queue_sample_run(sym)
                    st.rerun()
                if st.button(f"Remove {sym}", key=f"wl_rm_{sym}", use_container_width=True, type="secondary"):
                    st.session_state.watchlist.remove(sym)
                    save_watchlist(st.session_state.watchlist)
                    st.rerun()

    st.markdown('<div class="section-header" style="margin-top:24px;">🗂 Saved Research Reports</div>', unsafe_allow_html=True)
    search_hist = st.text_input("Search & filter reports by ticker or company", placeholder="Filter e.g., INFY, AAPL…")
    filtered = [
        r for r in st.session_state.run_history
        if not search_hist or search_hist.lower() in r.get("ticker", "").lower() or search_hist.lower() in r.get("query", "").lower()
    ]
    if not filtered:
        st.info("No matching saved reports yet. Run a stock analysis to build your research archive.")
    else:
        for r in filtered[:15]:
            rc1, rc2, rc3, rc4 = st.columns([3, 1.2, 1.1, 1.1])
            with rc1:
                st.write(f"**{r['ticker']}** — {r.get('timestamp', '')} · *{r.get('config', {}).get('report_depth', 'Memo')}*")
            with rc2:
                if st.button("Open", key=f"open_{r['id']}", use_container_width=True):
                    st.session_state.active_run = r
                    st.session_state.nav_section = NAV_SECTIONS[0]
                    st.rerun()
            with rc3:
                md_text = (r.get("state") or {}).get("draft", "")
                st.download_button("MD", md_text, f"AlphaAgents_{r['ticker']}.md", "text/markdown", key=f"dlmd_{r['id']}", use_container_width=True)
            with rc4:
                st.download_button(
                    "Excel",
                    generate_report_excel(r),
                    f"AlphaAgents_{r['ticker']}.xlsx",
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    key=f"dlxl_{r['id']}",
                    use_container_width=True,
                )
