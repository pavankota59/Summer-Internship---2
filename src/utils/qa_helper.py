"""
Grounded follow-up Q&A helper for AlphaAgents.
Answers user questions strictly using the current run's collected financial data,
Tavily snippets, NewsAPI articles, and final investment memo.
"""

import json
import logging
import os
from typing import Dict, Any, List, Tuple

logger = logging.getLogger(__name__)


def _build_grounding_context(run_record: Dict[str, Any]) -> str:
    state = run_record.get("state", {}) or {}
    ticker = run_record.get("ticker", "UNKNOWN")
    fin_raw = (state.get("financial_data") or {}).get("raw_data") or {}
    # Exclude lengthy price_history array from prompt context to keep token usage lean
    fin_compact = {
        "company_details": fin_raw.get("company_details", {}),
        "ratios": fin_raw.get("ratios", {}),
        "price_summary": fin_raw.get("price_summary", {}),
        "missing_metrics": (state.get("financial_data") or {}).get("missing_metrics", []),
    }
    web_list = state.get("web_research") or []
    news_items = (state.get("news_data") or {}).get("items") or []
    draft = state.get("draft", "")

    return (
        f"TICKER: {ticker}\n\n"
        f"FINANCIAL DATA:\n{json.dumps(fin_compact, indent=2, default=str)}\n\n"
        f"TAVILY WEB RESEARCH:\n{json.dumps(web_list, indent=2, default=str)[:2500]}\n\n"
        f"NEWSAPI ARTICLES:\n{json.dumps(news_items, indent=2, default=str)[:2500]}\n\n"
        f"FINAL MEMO:\n{draft[:3500]}"
    )


def _local_grounded_fallback(question: str, run_record: Dict[str, Any]) -> str:
    """Concise deterministic fallback when GOOGLE_API_KEY is missing or unreachable."""
    q = (question or "").lower()
    state = run_record.get("state", {}) or {}
    ticker = run_record.get("ticker", "")
    fin_raw = (state.get("financial_data") or {}).get("raw_data") or {}
    ratios = fin_raw.get("ratios") or {}
    price = fin_raw.get("price_summary") or {}
    news_items = (state.get("news_data") or {}).get("items") or []
    web_list = state.get("web_research") or []

    if any(k in q for k in ("news", "headline", "sentiment", "catalyst", "recent")):
        if not news_items:
            return f"No NewsAPI articles were collected for **{ticker}** in this run."
        lines = [f"Based on the collected NewsAPI articles for **{ticker}**:"]
        for it in news_items[:4]:
            url = it.get("url", "#")
            src = it.get("source", "Source")
            lines.append(
                f"- **{it.get('title')}** ([{src}]({url}), *{it.get('sentiment', 'Neutral')}*)"
            )
        return "\n".join(lines)

    if any(k in q for k in ("competitor", "rival", "peer", "market share", "position")):
        summary = web_list[0].get("summary", "") if web_list and isinstance(web_list[0], dict) else ""
        return summary or f"No Tavily competitive research snippets were stored for **{ticker}**."

    if any(k in q for k in ("p/e", "pe", "valuation", "ratio", "margin", "price", "growth", "market cap")):
        return (
            f"From the collected **yFinance** snapshot for **{ticker}**:\n"
            f"- **Current Price**: {price.get('current_price', 'N/A')} "
            f"(52W: {price.get('fifty_two_week_low', 'N/A')} – {price.get('fifty_two_week_high', 'N/A')})\n"
            f"- **Market Cap**: {ratios.get('market_cap', 'N/A')}\n"
            f"- **P/E**: {ratios.get('pe_ratio', 'N/A')} | **P/B**: {ratios.get('pb_ratio', 'N/A')} | **EV/EBITDA**: {ratios.get('ev_ebitda', 'N/A')}\n"
            f"- **Operating Margin**: {ratios.get('operating_margin', 'N/A')} | **Profit Margin**: {ratios.get('profit_margin', 'N/A')}\n"
            f"- **Revenue Growth (YoY)**: {ratios.get('revenue_growth', 'N/A')}"
        )

    return (
        f"*(Gemini is currently unavailable — showing grounded summary from **{ticker}** run data.)*\n\n"
        f"- **Valuation**: P/E `{ratios.get('pe_ratio', 'N/A')}`, Market Cap `{ratios.get('market_cap', 'N/A')}`, Price `{price.get('current_price', 'N/A')}`\n"
        f"- **News items collected**: {len(news_items)}\n"
        f"- **Competitive citations collected**: {len((web_list[0].get('citations') if web_list and isinstance(web_list[0], dict) else []) or [])}\n\n"
        "Try asking specifically about **valuation ratios**, **competitors**, or **recent news**."
    )


def answer_followup_question(
    question: str,
    run_record: Dict[str, Any],
    chat_history: List[Dict[str, str]],
) -> Tuple[str, str]:
    """
    Answer a follow-up question strictly grounded in the current run record.
    Returns (answer_markdown, mode) where mode is 'live' | 'mock' | 'failed'.
    """
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        return _local_grounded_fallback(question, run_record), "mock"

    try:
        from langchain_google_genai import ChatGoogleGenerativeAI

        context = _build_grounding_context(run_record)
        recent_turns = "\n".join(
            f"{m['role'].upper()}: {m['content']}" for m in (chat_history or [])[-6:]
        )

        prompt = (
            "You are AlphaAgents' grounded equity research assistant. "
            "Answer the user's follow-up question STRICTLY using the provided run data below. "
            "Do NOT invent numbers, dates, or external facts not present in the context. "
            "If a metric or fact is missing/N/A, say so plainly. Include markdown URL links when citing Tavily or NewsAPI items.\n\n"
            f"=== RUN DATA ===\n{context}\n\n"
            f"=== PRIOR CONVERSATION ===\n{recent_turns or 'None'}\n\n"
            f"USER QUESTION: {question}"
        )

        llm = ChatGoogleGenerativeAI(
            model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            google_api_key=api_key,
            temperature=0.1,
            max_retries=1,
            timeout=15,
        )
        resp = llm.invoke(prompt)
        content = (getattr(resp, "content", "") or "").strip()
        if content:
            return content, "live"
        return _local_grounded_fallback(question, run_record), "mock"
    except Exception as exc:
        logger.warning(f"Grounded Q&A Gemini error, using local fallback: {exc}")
        return _local_grounded_fallback(question, run_record), "failed"
