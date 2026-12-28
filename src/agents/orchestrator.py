import logging
import re
from typing import Dict, Any, Tuple

logger = logging.getLogger(__name__)

# Expanded ticker lookup mappings for popular Indian & US large-caps
TICKER_MAP: Dict[str, str] = {
    # Indian NSE large-caps
    "reliance": "RELIANCE.NS",
    "reliance industries": "RELIANCE.NS",
    "tcs": "TCS.NS",
    "tata consultancy": "TCS.NS",
    "tata consultancy services": "TCS.NS",
    "infosys": "INFY.NS",
    "infy": "INFY.NS",
    "hdfc bank": "HDFCBANK.NS",
    "hdfc": "HDFCBANK.NS",
    "icici bank": "ICICIBANK.NS",
    "icici": "ICICIBANK.NS",
    "wipro": "WIPRO.NS",
    "hcl tech": "HCLTECH.NS",
    "hcl technologies": "HCLTECH.NS",
    "hcl": "HCLTECH.NS",
    "sbi": "SBIN.NS",
    "state bank of india": "SBIN.NS",
    "bharti airtel": "BHARTIARTL.NS",
    "airtel": "BHARTIARTL.NS",
    "itc": "ITC.NS",
    "larsen": "LT.NS",
    "l&t": "LT.NS",
    "kotak": "KOTAKBANK.NS",
    "bajaj finance": "BAJFINANCE.NS",
    "axis bank": "AXISBANK.NS",
    "maruti": "MARUTI.NS",
    "maruti suzuki": "MARUTI.NS",
    "tata motors": "TATAMOTORS.NS",
    "asian paints": "ASIANPAINT.NS",
    "sun pharma": "SUNPHARMA.NS",
    "zomato": "ZOMATO.NS",
    "mahindra": "M&M.NS",
    "m&m": "M&M.NS",
    # US large-caps
    "apple": "AAPL",
    "aapl": "AAPL",
    "nvidia": "NVDA",
    "nvda": "NVDA",
    "microsoft": "MSFT",
    "msft": "MSFT",
    "alphabet": "GOOGL",
    "google": "GOOGL",
    "googl": "GOOGL",
    "amazon": "AMZN",
    "amzn": "AMZN",
    "meta": "META",
    "facebook": "META",
    "tesla": "TSLA",
    "tsla": "TSLA",
    "amd": "AMD",
    "intel": "INTC",
    "netflix": "NFLX",
    "nflx": "NFLX",
    "berkshire": "BRK-B",
    "jpmorgan": "JPM",
    "jp morgan": "JPM",
    "visa": "V",
    "broadcom": "AVGO",
    "qualcomm": "QCOM",
    "salesforce": "CRM",
    "oracle": "ORCL",
    "adobe": "ADBE",
}

# Common non-ticker words to ignore when extracting raw symbols from natural language queries
_STOPWORDS = {
    "ANALYZE", "ANALYSIS", "RESEARCH", "STOCK", "SHARE", "SHARES", "EQUITY",
    "REPORT", "MEMO", "ON", "FOR", "OF", "THE", "ABOUT", "CHECK", "EVALUATE",
    "REVIEW", "LOOK", "UP", "COMPANY", "CORP", "INC", "LTD", "LIMITED",
    "INDUSTRIES", "SERVICES", "TECH", "TECHNOLOGIES", "GROUP", "HOLDINGS",
    "PRICE", "FUNDAMENTALS", "VALUATION", "BUY", "SELL", "HOLD", "GIVE", "ME", "A", "AN",
}


def _clean_query(query: str) -> str:
    """Strip common leading verbs like 'Analyze ...' to isolate the company/ticker phrase."""
    cleaned = query.strip()
    cleaned = re.sub(
        r"^(?:please\s+)?(?:analyze|research|evaluate|review|check|look\s+up|assess|summarize)\s+",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s+(?:stock|shares?|equity|memo|report)$", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip(" .,!?;:")


def _lookup_yfinance_symbol(search_term: str) -> str | None:
    """Attempt live symbol lookup via yfinance Search API if installed and reachable."""
    try:
        import yfinance as yf
        if hasattr(yf, "Search"):
            res = yf.Search(search_term, max_results=3)
            quotes = getattr(res, "quotes", None) or []
            for q in quotes:
                symbol = q.get("symbol")
                quote_type = (q.get("quoteType") or "").upper()
                if symbol and quote_type in ("EQUITY", "ETF", ""):
                    return symbol.upper()
    except Exception as exc:
        logger.debug(f"yfinance live symbol search skipped for '{search_term}': {exc}")
    return None


def resolve_ticker_with_meta(query: str) -> Tuple[str, str]:
    """
    Resolves a query into (ticker_symbol, resolution_method).
    resolution_method is one of: 'explicit_suffix', 'dictionary', 'symbol', 'yfinance_search', 'fallback'.
    """
    if not query or not query.strip():
        return "TCS.NS", "fallback"

    query_lower = query.lower().strip()
    cleaned = _clean_query(query)
    cleaned_lower = cleaned.lower()

    # 1. Explicit exchange suffix (e.g., INFY.NS, RELIANCE.BO, AAPL.US, BRK.B)
    dot_match = re.search(r"\b([A-Za-z0-9_\-]+\.[A-Za-z]{1,4})\b", query)
    if dot_match:
        return dot_match.group(1).upper(), "explicit_suffix"

    # 2. Longest-first dictionary match on cleaned & full query
    for key in sorted(TICKER_MAP.keys(), key=len, reverse=True):
        if re.search(rf"\b{re.escape(key)}\b", cleaned_lower) or re.search(rf"\b{re.escape(key)}\b", query_lower):
            return TICKER_MAP[key], "dictionary"

    # 3. Direct bare ticker symbol (only when the cleaned query is a single token, e.g., "AAPL", "Analyze MSFT")
    tokens = re.findall(r"\b[A-Za-z][A-Za-z0-9\-]{0,9}\b", cleaned)
    if len(tokens) == 1 and tokens[0].upper() not in _STOPWORDS:
        candidate = tokens[0].upper()
        if tokens[0].isupper() or len(candidate) <= 5:
            return candidate, "symbol"

    # 4. Live yfinance Search fallback for natural-language company names
    if cleaned and len(cleaned) >= 2:
        live_sym = _lookup_yfinance_symbol(cleaned)
        if live_sym:
            return live_sym, "yfinance_search"

    # 5. Final fallback
    logger.warning(f"Could not resolve ticker for query '{query}'. Falling back to TCS.NS.")
    return "TCS.NS", "fallback"


def resolve_ticker(query: str) -> str:
    """
    Resolves a query into a stock ticker symbol.
    Uses dictionary lookup, explicit suffix detection, bare symbol extraction,
    and optional yfinance Search fallback. Defaults to TCS.NS if unresolved.
    """
    symbol, _ = resolve_ticker_with_meta(query)
    return symbol


def run_orchestrator(company_query: str) -> dict:
    """
    Orchestrates the research plan: parses queries, resolves the ticker symbol,
    and structures the sub-questions to send to the worker agents.
    """
    logger.info(f"Orchestrator building plan for query: {company_query}")
    resolved_sym, method = resolve_ticker_with_meta(company_query)

    sub_questions = [
        {
            "id": 1,
            "question": f"What is {resolved_sym}'s current financial health, growth, and key metrics?",
            "assigned_agent": "financial_data_agent",
        },
        {
            "id": 2,
            "question": f"What are the major news articles or press releases for {resolved_sym} over the last 7 days?",
            "assigned_agent": "news_agent",
        },
        {
            "id": 3,
            "question": f"Who are the key competitors of {resolved_sym} and how does the company compare to them?",
            "assigned_agent": "web_researcher_agent",
        },
        {
            "id": 4,
            "question": f"What is a fair valuation range for {resolved_sym} given its current ratios?",
            "assigned_agent": "financial_data_agent",
        },
    ]

    return {
        "query": company_query,
        "ticker": resolved_sym,
        "resolution_method": method,
        "sub_questions": sub_questions,
    }
