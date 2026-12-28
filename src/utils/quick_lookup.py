"""
Quick Lookup / Search helper for AlphaAgents.
Answers general financial term, metric, or concept doubts using Tavily search
results summarized by Gemini in 2-4 concise sentences with inline source links.
"""

import logging
import os
from typing import Dict, Any, List, Tuple

logger = logging.getLogger(__name__)


def is_company_related(query: str, active_run: Dict[str, Any] | None) -> bool:
    """Return True if the query appears to reference the currently loaded company report."""
    if not active_run:
        return False
    q = (query or "").lower().strip()
    if not q:
        return False

    ticker = (active_run.get("ticker") or "").lower()
    base_ticker = ticker.split(".")[0] if ticker else ""
    state = active_run.get("state") or {}
    details = ((state.get("financial_data") or {}).get("raw_data") or {}).get("company_details") or {}
    company_name = (details.get("name") or "").lower()

    if ticker and ticker in q:
        return True
    if base_ticker and len(base_ticker) >= 3 and base_ticker in q:
        return True
    if company_name:
        first_word = company_name.split()[0]
        if len(first_word) >= 4 and first_word in q:
            return True

    contextual_phrases = (
        "this stock", "this company", "this memo", "this report",
        "the company", "the stock", "its valuation", "its p/e",
        "its margin", "its revenue", "its growth", "its debt",
        "its competitors", "its news",
    )
    return any(phrase in q for phrase in contextual_phrases)


def _format_fallback_summary(query: str, results: List[Dict[str, Any]]) -> str:
    """Concise 2-4 sentence fallback built directly from Tavily results with inline links."""
    if not results:
        return f"No reference snippets were found for **{query}**. Try rephrasing with a specific metric (e.g., *EV/EBITDA*, *P/B ratio*, *Free Cash Flow*)."

    parts: List[str] = []
    for res in results[:2]:
        content = (res.get("content") or "").strip().replace("\n", " ")
        # Take first 1-2 sentences capped cleanly
        if len(content) > 260:
            content = content[:260].rsplit(" ", 1)[0] + "…"
        url = (res.get("url") or "").strip()
        src = url.split("//")[-1].split("/")[0].replace("www.", "") if url.startswith("http") else "Source"
        cite = f"([{src}]({url}))" if url.startswith("http") else f"({src})"
        if content:
            parts.append(f"{content} {cite}")

    return " ".join(parts) if parts else f"Looked up **{query}**, but returned snippets were empty."


def summarize_lookup_with_gemini(
    query: str,
    tavily_results: List[Dict[str, Any]],
) -> Tuple[str, str]:
    """
    Summarize a financial term, metric, or doubt in 2-4 clear sentences using Gemini
    grounded in the Tavily search results, preserving inline markdown source links.
    Returns (answer_markdown, mode) where mode is 'live' | 'mock' | 'failed'.
    """
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        return _format_fallback_summary(query, tavily_results), "mock"

    try:
        from langchain_google_genai import ChatGoogleGenerativeAI

        sources_block = "\n".join(
            f"- Title: {r.get('title', 'Source')} | URL: {r.get('url', '')} | Snippet: {(r.get('content') or '')[:450]}"
            for r in (tavily_results or [])[:3]
        ) or "No search snippets available."

        prompt = (
            "You are a concise financial educator embedded in an equity research dashboard.\n"
            f"Explain the following financial term, metric, or question in 2-4 clear, plain-English sentences: '{query}'\n"
            "Use the search snippets below when relevant and include inline markdown source links "
            "like ([domain](https://...)) using only the URLs provided below. Do not invent URLs or headings.\n\n"
            f"SEARCH SNIPPETS:\n{sources_block}"
        )

        llm = ChatGoogleGenerativeAI(
            model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            google_api_key=api_key,
            temperature=0.2,
            max_retries=1,
            timeout=15,
        )
        resp = llm.invoke(prompt)
        content = (getattr(resp, "content", "") or "").strip()
        if content:
            return content, "live"
        return _format_fallback_summary(query, tavily_results), "mock"
    except Exception as exc:
        logger.warning(f"Quick lookup Gemini summarization failed, using snippet fallback: {exc}")
        return _format_fallback_summary(query, tavily_results), "failed"
