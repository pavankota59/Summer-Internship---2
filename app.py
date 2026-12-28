"""
AlphaAgents — Streamlit Dashboard (v1.0)
Multi-Agent Equity Research Workflow (LangGraph · Gemini · Tavily · yFinance · NewsAPI)
"""

import json
import os
import sys
import time
from datetime import datetime
from typing import Dict, Any, List, Set

import pandas as pd
import streamlit as st

# ── Path & environment setup ───────────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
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

from src.graph import app_graph
from src.agents.orchestrator import resolve_ticker_with_meta
from src.agents.financial_data import run_financial_data_agent
from src.agents.web_researcher import run_web_researcher
from src.agents.news_agent import run_news_agent
from src.agents.writer import run_writer
from src.agents.critic import run_critic
from src.tools.yfinance_tool import fetch_financial_data
from src.tools.tavily_tool import search_web_with_meta
from src.tools.newsapi_tool import fetch_recent_news_with_meta
from src.utils.pdf_export import generate_memo_pdf
from src.utils.qa_helper import answer_followup_question
from src.utils.quick_lookup import is_company_related, summarize_lookup_with_gemini

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="AlphaAgents — Equity Research",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Cached data fetchers (TTL = 1 hour) ────────────────────────────────────────
@st.cache_data(ttl=3600, show_spinner=False)
def cached_fetch_financials(ticker: str) -> Dict[str, Any]:
    return fetch_financial_data(ticker)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_fetch_tavily(query: str, ticker: str) -> Dict[str, Any]:
    return search_web_with_meta(query, ticker)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_fetch_news(query: str, ticker: str, days: int = 7) -> Dict[str, Any]:
    return fetch_recent_news_with_meta(query, ticker, days=days)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_quick_lookup(query: str) -> Dict[str, Any]:
    """Cached general financial term/metric lookup (Tavily + Gemini 2-4 sentence summary)."""
    tavily_meta = search_web_with_meta(f"finance definition explanation {query}")
    results = tavily_meta.get("results", [])
    summary, llm_mode = summarize_lookup_with_gemini(query, results)
    return {
        "answer": summary,
        "tavily_mode": tavily_meta.get("source_mode", "mock"),
        "gemini_mode": llm_mode,
        "sources": [
            {"title": r.get("title", "Source"), "url": r.get("url", "#")}
            for r in results[:3]
            if (r.get("url") or "").startswith("http")
        ],
    }


# ── Constants ──────────────────────────────────────────────────────────────────
PIPELINE_STAGES = [
    ("orchestrator", "Orchestrator", "Orchestrator"),
    ("financial_data_agent", "Financial Data Agent", "Financials"),
    ("web_research_agent", "Web Research Agent", "Tavily"),
    ("news_agent", "News Agent", "NewsAPI"),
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
    "Apple (AAPL)": "AAPL",
    "Nvidia (NVDA)": "NVDA",
    "TCS (TCS.NS)": "TCS.NS",
    "Reliance Industries (RELIANCE.NS)": "RELIANCE.NS",
    "Microsoft (MSFT)": "MSFT",
}

# ── Session state initialization ───────────────────────────────────────────────
if "query_input" not in st.session_state:
    st.session_state.query_input = ""
if "last_preset" not in st.session_state:
    st.session_state.last_preset = "Select a preset or type a ticker..."
if "validation_error" not in st.session_state:
    st.session_state.validation_error = ""
if "active_run" not in st.session_state:
    st.session_state.active_run = None
if "run_history" not in st.session_state:
    st.session_state.run_history = []
if "qa_history" not in st.session_state:
    st.session_state.qa_history = {}  # {run_id_or_ticker: [{"role", "content", "mode"}]}
if "pending_auto_run" not in st.session_state:
    st.session_state.pending_auto_run = False
if "app_mode" not in st.session_state:
    st.session_state.app_mode = "Single Stock"
if "compare_results" not in st.session_state:
    st.session_state.compare_results = None
if "compare_ticker_a" not in st.session_state:
    st.session_state.compare_ticker_a = "INFY.NS"
if "compare_ticker_b" not in st.session_state:
    st.session_state.compare_ticker_b = "TCS.NS"
if "quick_lookup_result" not in st.session_state:
    st.session_state.quick_lookup_result = None

# ── Custom CSS (Dark Institutional Theme) ──────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

.stApp {
    background: linear-gradient(135deg, #0d0f1a 0%, #111827 50%, #0d1117 100%);
}

/* ── Compact Sidebar ── */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #111827 0%, #1a2035 100%);
    border-right: 1px solid #1e3a5f;
}
section[data-testid="stSidebar"] > div:first-child {
    padding-top: 0.7rem;
}

/* ── Header ── */
.alpha-header {
    background: linear-gradient(135deg, #1a3a6e 0%, #0f2d5e 45%, #1a1f3e 100%);
    border: 1px solid #1e4080;
    border-radius: 14px;
    padding: 18px 26px;
    margin-bottom: 14px;
    box-shadow: 0 4px 28px rgba(30, 64, 128, 0.28);
}
.alpha-header h1 {
    color: #e2e8f0;
    font-size: 1.85rem;
    font-weight: 700;
    margin: 0;
    letter-spacing: -0.4px;
}
.alpha-header p {
    color: #cbd5e1;
    margin: 4px 0 0 0;
    font-size: 0.88rem;
}
.badge {
    display: inline-block;
    background: rgba(59, 130, 246, 0.22);
    color: #93c5fd;
    border: 1px solid rgba(59, 130, 246, 0.45);
    border-radius: 20px;
    padding: 2px 10px;
    font-size: 0.72rem;
    font-weight: 600;
    margin-left: 8px;
    vertical-align: middle;
}

/* ── Horizontal Pipeline Stepper ── */
.stepper-wrap {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    background: rgba(15, 23, 42, 0.82);
    border: 1px solid #1e3a5f;
    border-radius: 12px;
    padding: 10px 14px;
    margin-bottom: 14px;
    flex-wrap: wrap;
}
.step-item {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 5px 10px;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
    border: 1px solid transparent;
    white-space: nowrap;
}
.step-done {
    background: rgba(16, 185, 129, 0.14);
    color: #34d399;
    border-color: rgba(16, 185, 129, 0.35);
}
.step-running {
    background: rgba(59, 130, 246, 0.18);
    color: #93c5fd;
    border-color: rgba(59, 130, 246, 0.55);
}
.step-pending {
    background: rgba(255, 255, 255, 0.04);
    color: #94a3b8;
    border-color: rgba(148, 163, 184, 0.2);
}
.step-arrow {
    color: #64748b;
    font-size: 0.85rem;
    font-weight: 700;
}

/* ── High-contrast Workflow Footer ── */
.workflow-footer {
    margin-top: 22px;
    padding: 12px 18px;
    background: rgba(15, 23, 42, 0.75);
    border: 1px solid #26436f;
    border-radius: 12px;
    text-align: center;
    color: #cbd5e1;
    font-size: 0.84rem;
    font-weight: 500;
    letter-spacing: 0.2px;
}
.wf-pill {
    display: inline-block;
    background: rgba(59, 130, 246, 0.14);
    color: #bfdbfe;
    border: 1px solid rgba(59, 130, 246, 0.32);
    border-radius: 999px;
    padding: 2px 10px;
    margin: 2px 3px;
    font-size: 0.76rem;
    font-weight: 600;
}

/* ── Quick Start Welcome Card ── */
.welcome-card {
    background: linear-gradient(135deg, #131c31 0%, #0f172a 100%);
    border: 1px solid #1e3a5f;
    border-radius: 14px;
    padding: 24px 28px 18px 28px;
    margin-bottom: 16px;
}
.welcome-card h2 {
    color: #e2e8f0;
    font-size: 1.32rem;
    font-weight: 700;
    margin: 0 0 8px 0;
}
.welcome-card p {
    color: #cbd5e1;
    font-size: 0.92rem;
    margin: 0 0 12px 0;
    line-height: 1.55;
}

/* ── KPI / Metric cards ── */
.metric-card {
    background: linear-gradient(135deg, #1e293b 0%, #1a2744 100%);
    border: 1px solid #1e3a5f;
    border-radius: 11px;
    padding: 14px 16px;
    text-align: center;
    transition: transform 0.15s ease, box-shadow 0.15s ease;
}
.metric-card:hover {
    transform: translateY(-1px);
    box-shadow: 0 6px 20px rgba(30, 64, 128, 0.22);
}
.metric-card .label {
    color: #94a3b8;
    font-size: 0.7rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.7px;
    margin-bottom: 4px;
}
.metric-card .value {
    color: #f1f5f9;
    font-size: 1.25rem;
    font-weight: 700;
    line-height: 1.2;
}
.metric-card .sub {
    color: #93c5fd;
    font-size: 0.74rem;
    margin-top: 3px;
}

/* ── Health Badges ── */
.health-row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    margin: 6px 0 10px 0;
}
.health-badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 11px;
    border-radius: 999px;
    font-size: 0.76rem;
    font-weight: 600;
    border: 1px solid transparent;
}
.hb-live {
    background: rgba(16, 185, 129, 0.14);
    color: #34d399;
    border-color: rgba(16, 185, 129, 0.35);
}
.hb-mock {
    background: rgba(245, 158, 11, 0.14);
    color: #fbbf24;
    border-color: rgba(245, 158, 11, 0.35);
}
.hb-failed {
    background: rgba(239, 68, 68, 0.15);
    color: #f87171;
    border-color: rgba(239, 68, 68, 0.38);
}

/* ── Verdict Pill ── */
.pill-approved {
    display: inline-block;
    background: rgba(16, 185, 129, 0.15);
    color: #34d399;
    border: 1px solid rgba(16, 185, 129, 0.4);
    border-radius: 20px;
    padding: 3px 12px;
    font-size: 0.78rem;
    font-weight: 600;
}
.pill-revise {
    display: inline-block;
    background: rgba(245, 158, 11, 0.15);
    color: #fbbf24;
    border: 1px solid rgba(245, 158, 11, 0.4);
    border-radius: 20px;
    padding: 3px 12px;
    font-size: 0.78rem;
    font-weight: 600;
}

/* ── Compact Sidebar Node List ── */
.node-row {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 5px 10px;
    border-radius: 7px;
    background: rgba(255, 255, 255, 0.03);
    margin-bottom: 4px;
    border: 1px solid rgba(255, 255, 255, 0.06);
}
.node-dot-done { color: #34d399; font-size: 0.9rem; font-weight: 700; }
.node-dot-run { color: #60a5fa; font-size: 0.9rem; font-weight: 700; }
.node-dot-pending { color: #64748b; font-size: 0.9rem; }
.node-label { color: #cbd5e1; font-size: 0.79rem; font-weight: 500; }
.node-label.done { color: #f1f5f9; }

/* ── Section headers ── */
.section-header {
    color: #93c5fd;
    font-size: 0.73rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 1.1px;
    margin: 14px 0 8px 0;
    padding-bottom: 5px;
    border-bottom: 1px solid #1e3a5f;
}

/* ── Memo container ── */
.memo-container {
    background: #0f172a;
    border: 1px solid #1e3a5f;
    border-radius: 12px;
    padding: 24px 28px;
    line-height: 1.72;
    color: #e2e8f0;
}
.memo-container h1, .memo-container h2, .memo-container h3 {
    color: #f1f5f9;
}
.memo-container h2 {
    border-bottom: 1px solid #1e3a5f;
    padding-bottom: 6px;
    margin-top: 22px;
}

/* ── Info / warning boxes ── */
.info-box {
    background: rgba(37, 99, 235, 0.10);
    border: 1px solid rgba(59, 130, 246, 0.32);
    border-radius: 9px;
    padding: 10px 14px;
    color: #bfdbfe;
    font-size: 0.84rem;
    margin-bottom: 12px;
}
.warn-box {
    background: rgba(234, 179, 8, 0.10);
    border: 1px solid rgba(234, 179, 8, 0.34);
    border-radius: 9px;
    padding: 10px 14px;
    color: #fef08a;
    font-size: 0.84rem;
    margin-bottom: 12px;
}

/* ── Buttons ── */
.stButton > button {
    background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
    color: white;
    border: none;
    border-radius: 9px;
    padding: 8px 16px;
    font-size: 0.88rem;
    font-weight: 600;
    transition: all 0.18s ease;
}
.stButton > button:hover {
    background: linear-gradient(135deg, #3b82f6 0%, #2563eb 100%);
    box-shadow: 0 4px 16px rgba(37, 99, 235, 0.4);
}
button[kind="secondary"] {
    background: rgba(30, 41, 59, 0.9) !important;
    border: 1px solid #33558a !important;
    color: #e2e8f0 !important;
}
button[kind="secondary"]:hover {
    background: rgba(37, 99, 235, 0.25) !important;
    border-color: #60a5fa !important;
    color: #ffffff !important;
}

.stTextInput > div > div > input {
    background: #1e293b;
    border: 1px solid #2b4a7a;
    color: #f1f5f9;
    border-radius: 8px;
}
.stTextInput > div > div > input:focus {
    border-color: #3b82f6;
    box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.22);
}

hr { border-color: #1e3a5f !important; }
#MainMenu, footer { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent; }
</style>
""", unsafe_allow_html=True)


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


def _render_sidebar_nodes_html(completed: Set[str], active: str = "") -> str:
    rows = []
    for key, label, _short in PIPELINE_STAGES:
        if key in completed:
            dot_cls, lbl_cls, icon = "node-dot-done", "node-label done", "✓"
        elif key == active:
            dot_cls, lbl_cls, icon = "node-dot-run", "node-label done", "◌"
        else:
            dot_cls, lbl_cls, icon = "node-dot-pending", "node-label", "○"
        rows.append(
            f'<div class="node-row"><span class="{dot_cls}">{icon}</span>'
            f'<span class="{lbl_cls}">{label}</span></div>'
        )
    return "".join(rows)


def _health_badge_html(name: str, mode: str) -> str:
    m = (mode or "mock").lower()
    if m == "live":
        return f'<span class="health-badge hb-live">● {name}: Live</span>'
    if m == "failed":
        return f'<span class="health-badge hb-failed">▲ {name}: Failed (Fallback)</span>'
    return f'<span class="health-badge hb-mock">◐ {name}: Mock / Fallback</span>'


def _workflow_footer_html() -> str:
    return (
        '<div class="workflow-footer">'
        'Workflow:&nbsp; '
        '<span class="wf-pill">Orchestrator</span> → '
        '<span class="wf-pill">yFinance + Tavily + NewsAPI (parallel)</span> → '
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
    st.session_state.app_mode = "Single Stock"
    st.session_state.validation_error = ""
    st.session_state.pending_auto_run = True


def _run_cached_pipeline(
    query: str,
    news_lookback_days: int,
    report_depth: str,
    risk_tone: str,
    on_stage=None,
) -> Dict[str, Any]:
    """
    Runs the full 6-stage pipeline using @st.cache_data(ttl=3600) wrappers for
    yFinance, Tavily, and NewsAPI so repeat runs are instant and save API quota.
    """
    start = time.time()
    completed: Set[str] = set()

    def _emit(done_node: str, next_node: str, ticker_sym: str, msg: str):
        completed.add(done_node)
        if on_stage:
            on_stage(set(completed), next_node, ticker_sym, msg)

    # 1. Orchestrator
    resolved_sym, res_method = resolve_ticker_with_meta(query)
    _emit("orchestrator", "financial_data_agent", resolved_sym, f"Resolved to {resolved_sym} — fetching fundamentals…")

    # 2. Financial Data (cached yFinance)
    raw_fin = cached_fetch_financials(resolved_sym)
    if raw_fin.get("success"):
        ratios = raw_fin.get("ratios", {}) or {}
        labels = {
            "market_cap": "Market Cap", "pe_ratio": "P/E Ratio", "pb_ratio": "P/B Ratio",
            "ev_ebitda": "EV/EBITDA", "debt_to_equity": "Debt-to-Equity",
            "profit_margin": "Profit Margin", "operating_margin": "Operating Margin",
            "revenue_growth": "Revenue Growth (YoY)", "ebitda_growth": "EBITDA Growth (YoY)",
        }
        missing_metrics = [lbl for k, lbl in labels.items() if ratios.get(k) in (None, "", "N/A")]
        from src.agents.financial_data import format_financial_report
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
    _emit("financial_data_agent", "web_research_agent", resolved_sym, f"Fetched yFinance data for {resolved_sym} — searching Tavily…")

    # 3. Web Research (cached Tavily)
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
    _emit("web_research_agent", "news_agent", resolved_sym, f"Completed Tavily search — fetching {news_lookback_days}-day NewsAPI digest…")

    # 4. News Digest (cached NewsAPI)
    news_meta = cached_fetch_news(resolved_sym, resolved_sym, days=news_lookback_days)
    articles = news_meta.get("articles", [])
    from src.agents.news_agent import evaluate_relevance_and_sentiment
    digest_parts = [f"### Recent News & Sentiment Analysis (Last {news_lookback_days} Days)"]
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
    news_result = {
        "success": True,
        "source_mode": news_meta.get("source_mode", "mock"),
        "source_reason": news_meta.get("reason", ""),
        "lookback_days": news_lookback_days,
        "digest": "\n\n".join(digest_parts) if articles else f"No material news identified in the last {news_lookback_days} days.",
        "items": structured_items,
    }
    _emit("news_agent", "writer", resolved_sym, f"Synthesizing {report_depth} ({risk_tone} lens) for {resolved_sym}…")

    # 5–6. Writer + Critic loop (up to 2 passes matching src/graph.py routing)
    critic_feedback: List[str] = []
    critic_history: List[Dict[str, Any]] = []
    verdict = "REVISE"
    loop_count = 0
    writer_res: Dict[str, Any] = {}

    while loop_count < 2:
        writer_res = run_writer({
            "financial_data": fin_result,
            "web_research": [web_result],
            "news_data": news_result,
            "critic_feedback": critic_feedback,
            "news_lookback_days": news_lookback_days,
            "report_depth": report_depth,
            "risk_tone": risk_tone,
        })
        _emit("writer", "critic", resolved_sym, f"Verifying citations, metrics & structure for {resolved_sym}…")

        critic_res = run_critic(writer_res["draft"], {
            "financial_data": fin_result,
            "web_research": [web_result],
            "news_data": news_result,
        })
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

    _emit("critic", "", resolved_sym, f"Completed verification for {resolved_sym}!")

    elapsed = time.time() - start
    state = {
        "query": query,
        "ticker": resolved_sym,
        "resolution_method": res_method,
        "news_lookback_days": news_lookback_days,
        "report_depth": report_depth,
        "risk_tone": risk_tone,
        "financial_data": fin_result,
        "web_research": [web_result],
        "news_data": news_result,
        "draft": writer_res.get("draft", ""),
        "references": writer_res.get("references", []),
        "llm_status": {
            "mode": writer_res.get("source_mode", "mock"),
            "reason": writer_res.get("source_reason", ""),
        },
        "critic_feedback": critic_feedback,
        "critic_verdict": verdict,
        "critic_history": critic_history,
        "loop_count": loop_count,
    }
    return {
        "id": f"{resolved_sym}_{int(time.time() * 1000)}",
        "timestamp": datetime.now().strftime("%H:%M:%S"),
        "query": query,
        "ticker": resolved_sym,
        "resolution_method": res_method,
        "config": {
            "news_lookback_days": news_lookback_days,
            "report_depth": report_depth,
            "risk_tone": risk_tone,
        },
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


def _sentiment_summary(news_items: List[Dict[str, Any]]) -> str:
    if not news_items:
        return "No articles"
    counts = {"Positive": 0, "Neutral": 0, "Cautious": 0}
    for it in news_items:
        s = it.get("sentiment", "Neutral")
        counts[s] = counts.get(s, 0) + 1
    top_title = news_items[0].get("title", "")[:65]
    return f"+{counts['Positive']} Pos / {counts['Neutral']} Neu / {counts['Cautious']} Caut. (Top: {top_title}…)"


# ══════════════════════════════════════════════════════════════════════════════
# SIDEBAR
# ══════════════════════════════════════════════════════════════════════════════
with st.sidebar:
    st.markdown("""
    <div style="text-align:center; padding: 6px 0 8px 0;">
        <div style="font-size:1.8rem; line-height:1;">📈</div>
        <div style="color:#e2e8f0; font-size:1.05rem; font-weight:700; margin-top:4px;">AlphaAgents <span style="color:#60a5fa; font-size:0.74rem;">v1.0</span></div>
        <div style="color:#94a3b8; font-size:0.73rem;">Multi-Agent Equity Research</div>
    </div>
    """, unsafe_allow_html=True)

    # Mode toggle
    mode = st.radio(
        "Research Mode",
        options=["Single Stock", "Compare Two"],
        horizontal=True,
        key="app_mode",
        label_visibility="collapsed",
    )

    st.markdown('<div class="section-header" style="margin-top:8px;">Research Query</div>', unsafe_allow_html=True)

    if mode == "Single Stock":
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
            "Company name or ticker",
            key="query_input",
            placeholder="e.g., Infosys, Apple, NVDA, TCS.NS",
            label_visibility="collapsed",
        )
        if query_text and query_text.strip():
            prev_sym, prev_method = resolve_ticker_with_meta(query_text)
            if prev_method != "fallback":
                st.caption(f"🎯 Resolves to `{prev_sym}` ({prev_method.replace('_', ' ')})")

        run_clicked = st.button("🚀  Run Research Workflow", use_container_width=True, type="primary")
        compare_clicked = False
    else:
        ticker_a = st.text_input("First company / ticker", key="compare_ticker_a", placeholder="e.g., INFY.NS")
        ticker_b = st.text_input("Second company / ticker", key="compare_ticker_b", placeholder="e.g., TCS.NS")
        compare_clicked = st.button("⚖️  Run Comparison", use_container_width=True, type="primary")
        run_clicked = False
        query_text = ""

    # ── Advanced Agent Settings ────────────────────────────────────────────────
    with st.expander("⚙️ Advanced Settings", expanded=False):
        news_window_label = st.selectbox("News lookback window", ["7 days", "30 days"], index=0)
        news_lookback_days = 7 if news_window_label == "7 days" else 30
        report_depth = st.selectbox("Report depth", ["Deep-Dive Memo", "Brief Summary"], index=0)
        risk_tone = st.selectbox("Investment horizon / risk tone", ["Balanced", "Conservative", "Growth-Focused"], index=0)
        if st.button("🧹 Clear API Cache (1h TTL)", use_container_width=True, type="secondary"):
            cached_fetch_financials.clear()
            cached_fetch_tavily.clear()
            cached_fetch_news.clear()
            cached_quick_lookup.clear()
            st.success("Cache cleared.")

    # ── Compact Agent Pipeline ─────────────────────────────────────────────────
    st.markdown('<div class="section-header">Agent Pipeline</div>', unsafe_allow_html=True)
    sidebar_nodes_placeholder = st.empty()
    initial_completed: Set[str] = (
        {k for k, _, _ in PIPELINE_STAGES}
        if (mode == "Single Stock" and st.session_state.active_run) or (mode == "Compare Two" and st.session_state.compare_results)
        else set()
    )
    sidebar_nodes_placeholder.markdown(
        _render_sidebar_nodes_html(initial_completed), unsafe_allow_html=True
    )

    # ── Recent Runs History ────────────────────────────────────────────────────
    st.markdown('<div class="section-header">Recent Runs</div>', unsafe_allow_html=True)
    if not st.session_state.run_history:
        st.caption("No completed runs yet this session.")
    else:
        for run in st.session_state.run_history[:6]:
            is_current = (
                mode == "Single Stock"
                and st.session_state.active_run is not None
                and st.session_state.active_run.get("id") == run.get("id")
            )
            prefix = "▸ " if is_current else ""
            if st.button(
                f"{prefix}{run['ticker']} · {run['timestamp']}",
                key=f"hist_{run['id']}",
                use_container_width=True,
                type="primary" if is_current else "secondary",
            ):
                st.session_state.active_run = run
                st.session_state.app_mode = "Single Stock"
                st.session_state.validation_error = ""
                st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# MAIN AREA
# ══════════════════════════════════════════════════════════════════════════════
st.markdown("""
<div class="alpha-header">
    <h1>📈 AlphaAgents <span class="badge">v1.0</span></h1>
    <p>Multi-Agent Equity Research Workflow — LangGraph · yFinance · Tavily · NewsAPI · Gemini</p>
</div>
""", unsafe_allow_html=True)

stepper_placeholder = st.empty()
stepper_placeholder.markdown(_render_stepper_html(initial_completed), unsafe_allow_html=True)

# ── Compact Quick Lookup / Financial Term Search Bar ───────────────────────────
with st.form(key="quick_lookup_form", clear_on_submit=True):
    lk_col1, lk_col2 = st.columns([5.2, 0.8])
    with lk_col1:
        lookup_query = st.text_input(
            "🔍 Have a doubt? Search a financial term, metric, or question...",
            placeholder="e.g., What is EV/EBITDA? · What does P/B mean? · How is revenue growth calculated?",
            label_visibility="visible",
        )
    with lk_col2:
        st.markdown("<div style='height:28px;'></div>", unsafe_allow_html=True)
        lookup_submitted = st.form_submit_button("Lookup", use_container_width=True)

if lookup_submitted and lookup_query and lookup_query.strip():
    q_clean = lookup_query.strip()
    active_ctx = st.session_state.active_run if mode == "Single Stock" else None
    with st.spinner("Looking up answer…"):
        if active_ctx and is_company_related(q_clean, active_ctx):
            ans_text, ans_mode = answer_followup_question(q_clean, active_ctx, [])
            st.session_state.quick_lookup_result = {
                "query": q_clean,
                "answer": ans_text,
                "source_label": f"Grounded in {active_ctx['ticker']} report ({'Gemini Live' if ans_mode == 'live' else 'Local Fallback'})",
                "sources": [],
            }
        else:
            lk_res = cached_quick_lookup(q_clean)
            st.session_state.quick_lookup_result = {
                "query": q_clean,
                "answer": lk_res["answer"],
                "source_label": f"Tavily ({lk_res['tavily_mode']}) · Gemini ({lk_res['gemini_mode']}) · cached 1h",
                "sources": lk_res.get("sources", []),
            }

if st.session_state.quick_lookup_result:
    lk = st.session_state.quick_lookup_result
    lk_card_col, lk_close_col = st.columns([11, 1])
    with lk_card_col:
        st.markdown(
            f'<div class="info-box" style="margin-bottom:4px; border-color:rgba(96,165,250,0.45); background:rgba(15,23,42,0.88);">'
            f'<div style="color:#93c5fd; font-size:0.76rem; font-weight:700; margin-bottom:4px;">'
            f'🔍 Quick Lookup: {lk["query"]}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        st.markdown(lk["answer"])
        st.caption(f"ℹ️ {lk['source_label']}")
    with lk_close_col:
        if st.button("✕", key="dismiss_quick_lookup", help="Dismiss lookup result", type="secondary"):
            st.session_state.quick_lookup_result = None
            st.rerun()

status_placeholder = st.empty()

# ══════════════════════════════════════════════════════════════════════════════
# COMPARE TWO MODE
# ══════════════════════════════════════════════════════════════════════════════
if mode == "Compare Two":
    if compare_clicked:
        err_a = _validate_user_query(ticker_a)
        err_b = _validate_user_query(ticker_b)
        if err_a or err_b:
            st.markdown(
                f'<div class="warn-box">⚠️ Please enter two valid company names or tickers.</div>',
                unsafe_allow_html=True,
            )
        else:
            with st.spinner(f"Running multi-agent research for {ticker_a} and {ticker_b}…"):
                def _cmp_stage(done_set, active_key, sym, msg):
                    stepper_placeholder.markdown(_render_stepper_html(done_set, active=active_key), unsafe_allow_html=True)
                    sidebar_nodes_placeholder.markdown(_render_sidebar_nodes_html(done_set, active=active_key), unsafe_allow_html=True)
                    status_placeholder.markdown(f'<div class="info-box">⚙️ &nbsp;<b>{sym}:</b> {msg}</div>', unsafe_allow_html=True)

                res_a = _run_cached_pipeline(ticker_a.strip(), news_lookback_days, report_depth, risk_tone, on_stage=_cmp_stage)
                res_b = _run_cached_pipeline(ticker_b.strip(), news_lookback_days, report_depth, risk_tone, on_stage=_cmp_stage)
                st.session_state.compare_results = (res_a, res_b)
                # Also store both in Recent Runs for easy single-stock drill-down
                for rec in (res_b, res_a):
                    st.session_state.run_history.insert(0, rec)
                st.session_state.run_history = st.session_state.run_history[:10]
                st.rerun()

    cmp = st.session_state.compare_results
    if not cmp:
        st.markdown("""
        <div class="welcome-card">
            <h2>⚖️ Side-by-Side Equity Comparison</h2>
            <p>
                Enter two companies or tickers in the sidebar (e.g., <b>INFY.NS</b> vs <b>TCS.NS</b> or <b>AAPL</b> vs <b>NVDA</b>)
                and click <b>Run Comparison</b> to compare valuation ratios, news sentiment, competitive strengths, and key risks side by side.
            </p>
        </div>
        """, unsafe_allow_html=True)
    else:
        run_a, run_b = cmp
        st.markdown('<div class="section-header">Side-by-Side Comparison Matrix</div>', unsafe_allow_html=True)
        sa, sb = run_a["state"], run_b["state"]
        fa = (sa.get("financial_data") or {}).get("raw_data") or {}
        fb = (sb.get("financial_data") or {}).get("raw_data") or {}
        ra, rb = fa.get("ratios") or {}, fb.get("ratios") or {}
        pa, pb = fa.get("price_summary") or {}, fb.get("price_summary") or {}
        is_in_a = run_a["ticker"].upper().endswith((".NS", ".BO"))
        is_in_b = run_b["ticker"].upper().endswith((".NS", ".BO"))

        def _top_strength(st_dict: Dict[str, Any]) -> str:
            wr = st_dict.get("web_research") or []
            if wr and isinstance(wr[0], dict):
                raw_res = wr[0].get("raw_results") or []
                if raw_res:
                    return raw_res[0].get("content", "")[:140] + "…"
            return "See individual memo"

        def _risk_line(tone: str) -> str:
            if tone == "Conservative":
                return "Multiple compression, leverage sensitivity, margin durability"
            if tone == "Growth-Focused":
                return "Execution risk on growth initiatives, peer disruption, rate volatility"
            return "Macro capex slowdown, pricing pressure, FX/rate volatility"

        rows = [
            ("Company", (fa.get("company_details") or {}).get("name", run_a["ticker"]), (fb.get("company_details") or {}).get("name", run_b["ticker"])),
            ("Sector", (fa.get("company_details") or {}).get("sector", "N/A"), (fb.get("company_details") or {}).get("sector", "N/A")),
            ("Current Price", _fmt_currency(pa.get("current_price"), is_in_a), _fmt_currency(pb.get("current_price"), is_in_b)),
            ("Market Cap", _fmt_currency(ra.get("market_cap"), is_in_a), _fmt_currency(rb.get("market_cap"), is_in_b)),
            ("Trailing P/E", _fmt_ratio(ra.get("pe_ratio")), _fmt_ratio(rb.get("pe_ratio"))),
            ("Price-to-Book", _fmt_ratio(ra.get("pb_ratio")), _fmt_ratio(rb.get("pb_ratio"))),
            ("EV/EBITDA", _fmt_ratio(ra.get("ev_ebitda")), _fmt_ratio(rb.get("ev_ebitda"))),
            ("Operating Margin", _fmt_pct(ra.get("operating_margin")), _fmt_pct(rb.get("operating_margin"))),
            ("Profit Margin", _fmt_pct(ra.get("profit_margin")), _fmt_pct(rb.get("profit_margin"))),
            ("Revenue Growth (YoY)", _fmt_pct(ra.get("revenue_growth")), _fmt_pct(rb.get("revenue_growth"))),
            ("1-Year Return", _fmt_pct(pa.get("one_year_return_pct")), _fmt_pct(pb.get("one_year_return_pct"))),
            (f"{run_a['config']['news_lookback_days']}D News Sentiment", _sentiment_summary((sa.get("news_data") or {}).get("items", [])), _sentiment_summary((sb.get("news_data") or {}).get("items", []))),
            ("Competitive Strengths", _top_strength(sa), _top_strength(sb)),
            ("Key Risks", _risk_line(run_a["config"]["risk_tone"]), _risk_line(run_b["config"]["risk_tone"])),
        ]
        df_cmp = pd.DataFrame(rows, columns=["Metric / Dimension", run_a["ticker"], run_b["ticker"]])
        st.dataframe(df_cmp, use_container_width=True, hide_index=True)

        # Data source health side-by-side
        hc1, hc2 = st.columns(2)
        with hc1:
            st.caption(f"**{run_a['ticker']} Source Health** ({run_a['elapsed']:.1f}s)")
            st.markdown(
                f'<div class="health-row">{"".join(_health_badge_html(k, run_a["source_health"].get(k, "mock")) for k in ("yFinance", "Tavily", "NewsAPI", "Gemini"))}</div>',
                unsafe_allow_html=True,
            )
        with hc2:
            st.caption(f"**{run_b['ticker']} Source Health** ({run_b['elapsed']:.1f}s)")
            st.markdown(
                f'<div class="health-row">{"".join(_health_badge_html(k, run_b["source_health"].get(k, "mock")) for k in ("yFinance", "Tavily", "NewsAPI", "Gemini"))}</div>',
                unsafe_allow_html=True,
            )

    st.markdown(_workflow_footer_html(), unsafe_allow_html=True)
    st.stop()


# ══════════════════════════════════════════════════════════════════════════════
# SINGLE STOCK MODE
# ══════════════════════════════════════════════════════════════════════════════
should_run = False
effective_query = query_text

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
    st.markdown(
        f'<div class="warn-box">⚠️ {st.session_state.validation_error}</div>',
        unsafe_allow_html=True,
    )

if should_run:
    def _on_stage(done_set, active_key, sym, msg):
        stepper_placeholder.markdown(_render_stepper_html(done_set, active=active_key), unsafe_allow_html=True)
        sidebar_nodes_placeholder.markdown(_render_sidebar_nodes_html(done_set, active=active_key), unsafe_allow_html=True)
        status_placeholder.markdown(f'<div class="info-box">⚙️ &nbsp;<b>{msg}</b></div>', unsafe_allow_html=True)

    try:
        run_record = _run_cached_pipeline(
            effective_query.strip(),
            news_lookback_days=news_lookback_days,
            report_depth=report_depth,
            risk_tone=risk_tone,
            on_stage=_on_stage,
        )
    except Exception as exc:
        status_placeholder.empty()
        st.error(f"❌ Workflow error: {exc}")
        import traceback
        st.code(traceback.format_exc(), language="python")
        st.stop()

    st.session_state.active_run = run_record
    st.session_state.run_history.insert(0, run_record)
    st.session_state.run_history = st.session_state.run_history[:10]
    st.rerun()

active_run = st.session_state.active_run

if active_run is None:
    st.markdown("""
    <div class="welcome-card">
        <h2>👋 Welcome to AlphaAgents</h2>
        <p>
            Generate an institutional-grade investment memo featuring live fundamentals &amp; KPIs,
            an interactive 6M/1Y price chart, Tavily-cited competitor positioning, NewsAPI sentiment,
            Gemini thesis synthesis, and Critic-verified quality checks.
        </p>
        <div style="color:#93c5fd; font-size:0.75rem; font-weight:700; text-transform:uppercase; letter-spacing:1px; margin-bottom:8px;">
            Quick Start — Click a sample company to run immediately
        </div>
    </div>
    """, unsafe_allow_html=True)

    btn_cols = st.columns(len(SAMPLE_TICKERS))
    for col, (sym, name) in zip(btn_cols, SAMPLE_TICKERS):
        with col:
            st.button(
                f"📊 {sym} · {name}",
                key=f"quick_{sym}",
                use_container_width=True,
                type="secondary",
                on_click=_queue_sample_run,
                args=(sym,),
            )

    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("""
        <div class="metric-card">
            <div class="label">Pipeline</div>
            <div class="value">6 Agents</div>
            <div class="sub">LangGraph state machine</div>
        </div>""", unsafe_allow_html=True)
    with c2:
        st.markdown("""
        <div class="metric-card">
            <div class="label">Data Sources</div>
            <div class="value">4 Feeds</div>
            <div class="sub">yFinance · Tavily · NewsAPI · Gemini</div>
        </div>""", unsafe_allow_html=True)
    with c3:
        st.markdown("""
        <div class="metric-card">
            <div class="label">Exports &amp; Q&amp;A</div>
            <div class="value">MD · PDF · JSON</div>
            <div class="sub">Plus grounded follow-up chat</div>
        </div>""", unsafe_allow_html=True)

    st.markdown(_workflow_footer_html(), unsafe_allow_html=True)

else:
    state = active_run["state"]
    run_id = active_run["id"]
    ticker = active_run["ticker"]
    elapsed = active_run["elapsed"]
    cfg = active_run.get("config", {"news_lookback_days": 7, "report_depth": "Deep-Dive Memo", "risk_tone": "Balanced"})
    health: Dict[str, str] = active_run["source_health"]
    reasons: Dict[str, str] = active_run.get("source_reasons", {})

    fin_data = state.get("financial_data", {}) or {}
    raw_fin = fin_data.get("raw_data", {}) or {}
    details = raw_fin.get("company_details", {}) or {}
    ratios = raw_fin.get("ratios", {}) or {}
    price = raw_fin.get("price_summary", {}) or {}
    price_history = raw_fin.get("price_history", []) or []
    missing_metrics: List[str] = fin_data.get("missing_metrics", []) or []
    is_indian = ticker.upper().endswith((".NS", ".BO"))

    draft = state.get("draft", "")
    verdict = state.get("critic_verdict", "APPROVED")
    iterations = state.get("loop_count", 1)
    critic_history = state.get("critic_history", []) or []
    critic_feedback = state.get("critic_feedback", []) or []
    company_name = details.get("name") or ticker

    verdict_pill = (
        '<span class="pill-approved">✓ APPROVED</span>'
        if verdict == "APPROVED"
        else f'<span class="pill-revise">↺ {verdict}</span>'
    )
    status_placeholder.markdown(
        f'<div class="info-box" style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px;">'
        f'<span>✅ &nbsp;<b>{company_name} ({ticker})</b> &nbsp;·&nbsp; {cfg["report_depth"]} &nbsp;·&nbsp; '
        f'{cfg["risk_tone"]} &nbsp;·&nbsp; {cfg["news_lookback_days"]}D news &nbsp;·&nbsp; {elapsed:.1f}s</span>'
        f'{verdict_pill}</div>',
        unsafe_allow_html=True,
    )

    # Data Source Health Badges
    badges_html = "".join(
        _health_badge_html(src_name, health.get(src_name, "mock"))
        for src_name in ("yFinance", "Tavily", "NewsAPI", "Gemini")
    )
    st.markdown(f'<div class="health-row">{badges_html}</div>', unsafe_allow_html=True)

    non_live_notes = [
        f"**{k}**: {reasons[k]}"
        for k in ("yFinance", "Tavily", "NewsAPI", "Gemini")
        if health.get(k) in ("mock", "failed") and reasons.get(k)
    ]
    if non_live_notes:
        st.caption("ℹ️ " + " · ".join(non_live_notes))

    # Top Institutional KPI Row
    st.markdown('<div class="section-header">Key Valuation &amp; Market Snapshot</div>', unsafe_allow_html=True)
    cur_price_str = _fmt_currency(price.get("current_price"), is_indian)
    ret_1y_str = _fmt_pct(price.get("one_year_return_pct"))
    low_52w = _fmt_currency(price.get("fifty_two_week_low"), is_indian)
    high_52w = _fmt_currency(price.get("fifty_two_week_high"), is_indian)
    range_52w = f"{low_52w} – {high_52w}" if low_52w != "N/A" and high_52w != "N/A" else "N/A"

    k1, k2, k3, k4 = st.columns(4)
    kpis = [
        (k1, "Market Cap", _fmt_currency(ratios.get("market_cap"), is_indian), f"Price: {cur_price_str}"),
        (k2, "P/E Ratio", _fmt_ratio(ratios.get("pe_ratio")), f"P/B: {_fmt_ratio(ratios.get('pb_ratio'))}"),
        (k3, "52W Range", range_52w, f"1Y Return: {ret_1y_str}"),
        (k4, "Revenue Growth", _fmt_pct(ratios.get("revenue_growth")), f"Op. Margin: {_fmt_pct(ratios.get('operating_margin'))}"),
    ]
    for col, label, value, sub in kpis:
        with col:
            st.markdown(f"""
            <div class="metric-card">
                <div class="label">{label}</div>
                <div class="value">{value}</div>
                <div class="sub">{sub}</div>
            </div>""", unsafe_allow_html=True)

    if missing_metrics:
        st.markdown(
            f'<div class="warn-box" style="margin-top:12px;">'
            f'⚠️ <b>Financial Data Completeness Notice:</b> Missing/N/A metrics from yFinance '
            f'(flagged inside memo, not fabricated): <b>{", ".join(missing_metrics)}</b>.'
            f'</div>',
            unsafe_allow_html=True,
        )

    # Interactive 6M / 1Y Price Chart
    if price_history:
        chart_hdr_col, chart_ctrl_col = st.columns([4, 1])
        with chart_hdr_col:
            st.markdown('<div class="section-header" style="margin-top:16px;">Interactive Price Performance</div>', unsafe_allow_html=True)
        with chart_ctrl_col:
            timeframe = st.radio(
                "Timeframe", options=["6M", "1Y"], horizontal=True, label_visibility="collapsed",
                key=f"tf_{run_id}",
            )

        df_hist = pd.DataFrame(price_history)
        if not df_hist.empty and "date" in df_hist.columns and "close" in df_hist.columns:
            df_hist["date"] = pd.to_datetime(df_hist["date"])
            df_hist = df_hist.dropna(subset=["close"]).sort_values("date")
            df_plot = (
                df_hist[df_hist["date"] >= df_hist["date"].max() - pd.DateOffset(months=6)]
                if timeframe == "6M"
                else df_hist
            )
            if not df_plot.empty:
                st.area_chart(
                    df_plot.set_index("date")["close"],
                    color="#3b82f6",
                    height=240,
                    use_container_width=True,
                )

    # Collapsible Critic Review Log
    with st.expander(f"📋 Critic Review Log — {verdict} ({iterations} pass{'es' if iterations != 1 else ''})", expanded=False):
        if critic_history:
            for entry in critic_history:
                st.markdown(f"**Pass {entry.get('iteration', 1)} — `{entry.get('status', '—')}`**")
                for chk in entry.get("checks", []):
                    st.markdown(f"- {'✅' if chk.get('passed') else '❌'} **{chk.get('name')}**: {chk.get('detail')}")
                if entry.get("issues"):
                    st.markdown("  - *Revisions requested:* " + "; ".join(entry["issues"]))
                st.caption(entry.get("feedback", ""))
        elif critic_feedback:
            for idx, fb in enumerate(critic_feedback, 1):
                st.markdown(f"**Pass {idx}:** {fb}")

    # Investment Memo & Downloads (MD, PDF, Raw JSON)
    st.markdown('<div class="section-header" style="margin-top:16px;">Generated Investment Research Memo</div>', unsafe_allow_html=True)

    if draft:
        raw_export_payload = {
            "ticker": ticker,
            "query": active_run["query"],
            "timestamp": active_run["timestamp"],
            "config": cfg,
            "source_health": health,
            "source_reasons": reasons,
            "financial_data": {
                k: v for k, v in (raw_fin.items()) if k != "price_history"
            },
            "price_history_points": len(price_history),
            "missing_metrics": missing_metrics,
            "web_research": state.get("web_research", []),
            "news_data": state.get("news_data", {}),
            "critic_history": critic_history,
        }
        raw_json_bytes = json.dumps(raw_export_payload, indent=2, default=str).encode("utf-8")

        dl1, dl2, dl3, _sp = st.columns([1.2, 1.2, 1.35, 2.25])
        with dl1:
            st.download_button(
                label="⬇️ Download (.md)",
                data=draft,
                file_name=f"AlphaAgents_{ticker}_research_memo.md",
                mime="text/markdown",
                use_container_width=True,
            )
        with dl2:
            pdf_bytes = generate_memo_pdf(draft, title=f"AlphaAgents Memo - {company_name} ({ticker})")
            st.download_button(
                label="📄 Download (.pdf)",
                data=pdf_bytes,
                file_name=f"AlphaAgents_{ticker}_research_memo.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
        with dl3:
            st.download_button(
                label="🧾 Export Raw Data (JSON)",
                data=raw_json_bytes,
                file_name=f"AlphaAgents_{ticker}_raw_data.json",
                mime="application/json",
                use_container_width=True,
            )

    tab_rendered, tab_raw = st.tabs(["📄 Formatted Memo", "🗒 Raw Markdown"])
    with tab_rendered:
        if draft:
            st.markdown('<div class="memo-container">', unsafe_allow_html=True)
            st.markdown(draft)
            st.markdown('</div>', unsafe_allow_html=True)
        else:
            st.warning("No draft was generated.")
    with tab_raw:
        if draft:
            st.code(draft, language="markdown")

    # ── Grounded Follow-Up Q&A Chat (Scoped per Run/Ticker) ────────────────────
    st.markdown(f'<div class="section-header" style="margin-top:22px;">💬 Follow-Up Q&amp;A — {ticker}</div>', unsafe_allow_html=True)
    qa_key = f"{ticker}::{run_id}"
    chat_log: List[Dict[str, str]] = st.session_state.qa_history.setdefault(qa_key, [])

    for msg in chat_log:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant" and msg.get("mode"):
                mode_tag = "Gemini Live" if msg["mode"] == "live" else "Grounded Local Fallback"
                st.caption(f"Source: {mode_tag}")

    with st.form(key=f"qa_form_{run_id}", clear_on_submit=True):
        qcol1, qcol2 = st.columns([5, 1])
        with qcol1:
            followup_q = st.text_input(
                "Follow-up question",
                placeholder=f"Ask a follow-up question about {ticker}… (e.g., How is valuation vs margins?)",
                label_visibility="collapsed",
            )
        with qcol2:
            ask_clicked = st.form_submit_button("Ask", use_container_width=True)

    if ask_clicked and followup_q and followup_q.strip():
        chat_log.append({"role": "user", "content": followup_q.strip()})
        with st.spinner(f"Answering from {ticker}'s report data…"):
            ans, ans_mode = answer_followup_question(followup_q.strip(), active_run, chat_log)
        chat_log.append({"role": "assistant", "content": ans, "mode": ans_mode})
        st.rerun()

    st.markdown(_workflow_footer_html(), unsafe_allow_html=True)
