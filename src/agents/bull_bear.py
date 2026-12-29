"""
Bull, Bear, and Synthesis analytical roles for AlphaAgents.
Strictly grounded in collected financial, technical, web research, and news data.
Never fabricates missing metrics.
"""

import logging
import os
from typing import Dict, Any, List, Tuple

logger = logging.getLogger(__name__)


def _safe_float(val) -> float | None:
    try:
        if val in (None, "", "N/A"):
            return None
        return float(val)
    except Exception:
        return None


def _maybe_gemini(prompt: str, ai_model: str = "gemini-2.5-flash") -> Tuple[str | None, str]:
    """Optional Gemini synthesis call (skipped during automated pytest runs)."""
    if os.getenv("PYTEST_CURRENT_TEST") or ai_model == "Template Only":
        return None, "mock"
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        return None, "mock"
    try:
        from langchain_google_genai import ChatGoogleGenerativeAI
        llm = ChatGoogleGenerativeAI(
            model=ai_model or os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            google_api_key=api_key,
            temperature=0.25,
            max_retries=1,
            timeout=15,
        )
        resp = llm.invoke(prompt)
        text = (getattr(resp, "content", "") or "").strip()
        if text:
            return text, "live"
        return None, "mock"
    except Exception as exc:
        logger.warning(f"Bull/Bear Gemini call failed, using rule-based synthesis: {exc}")
        return None, "failed"


def run_bull_agent(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Identifies company strengths, growth opportunities, and positive indicators."""
    fin = (inputs.get("financial_data") or {}).get("raw_data") or {}
    ratios = fin.get("ratios") or {}
    price = fin.get("price_summary") or {}
    tech = fin.get("technicals") or {}
    details = fin.get("company_details") or {}
    news = inputs.get("news_data") or {}
    symbol = details.get("symbol") or (inputs.get("financial_data") or {}).get("ticker") or "TICKER"

    points: List[str] = []

    rev_g = _safe_float(ratios.get("revenue_growth"))
    if rev_g is not None and rev_g > 0:
        pct = rev_g * 100 if -1 <= rev_g <= 1 else rev_g
        points.append(f"**Positive Top-Line Growth:** YoY revenue growth of **{pct:.2f}%** supports demand expansion.")

    prof_m = _safe_float(ratios.get("profit_margin"))
    if prof_m is not None and prof_m > 0.10:
        pct = prof_m * 100 if -1 <= prof_m <= 1 else prof_m
        points.append(f"**Healthy Profitability:** Net profit margin of **{pct:.2f}%** reflects strong pricing power and cost control.")

    op_m = _safe_float(ratios.get("operating_margin"))
    if op_m is not None and op_m > 0.15:
        pct = op_m * 100 if -1 <= op_m <= 1 else op_m
        points.append(f"**Operating Leverage:** Operating margin stands at **{pct:.2f}%**, indicating disciplined core execution.")

    ret_1y = _safe_float(price.get("one_year_return_pct"))
    if ret_1y is not None and ret_1y > 0:
        points.append(f"**Constructive Price Momentum:** Delivered a **{ret_1y:.2f}%** return over the past 1 year.")

    if tech.get("signal") == "Bullish":
        points.append(
            f"**Bullish Technical Structure:** Price trading with positive trend signal (RSI-14: **{tech.get('rsi_14')}**)."
        )

    div_y = _safe_float(ratios.get("dividend_yield"))
    if div_y is not None and div_y > 0:
        pct = div_y * 100 if div_y < 1 else div_y
        points.append(f"**Shareholder Return Support:** Dividend yield of **{pct:.2f}%** provides cash return cushion.")

    pos_news = [it for it in (news.get("items") or []) if it.get("sentiment") == "Positive"]
    for it in pos_news[:2]:
        url = it.get("url", "")
        src = it.get("source", "News")
        link = f"([{src}]({url}))" if str(url).startswith("http") else f"({src})"
        points.append(f"**Positive Catalyst:** {it.get('title')} {link}")

    if not points:
        points.append(
            f"**Established Market Presence:** {details.get('name', symbol)} operates in the {details.get('sector', 'equity')} sector with ongoing institutional coverage."
        )

    return {
        "ticker": symbol,
        "points": points,
        "score": min(100, 40 + len(points) * 12),
    }


def run_bear_agent(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """Identifies financial weaknesses, risks, valuation concerns, and negative indicators."""
    fin_wrap = inputs.get("financial_data") or {}
    fin = fin_wrap.get("raw_data") or {}
    ratios = fin.get("ratios") or {}
    price = fin.get("price_summary") or {}
    tech = fin.get("technicals") or {}
    details = fin.get("company_details") or {}
    missing = fin_wrap.get("missing_metrics") or []
    news = inputs.get("news_data") or {}
    symbol = details.get("symbol") or fin_wrap.get("ticker") or "TICKER"

    points: List[str] = []

    pe = _safe_float(ratios.get("pe_ratio"))
    if pe is not None and pe > 30:
        points.append(f"**Elevated Valuation Multiple:** Trailing P/E of **{pe:.2f}x** leaves less margin of safety if growth decelerates.")

    dte = _safe_float(ratios.get("debt_to_equity"))
    if dte is not None and dte > 100:
        points.append(f"**Leverage Sensitivity:** Elevated Debt-to-Equity ratio (**{dte:.1f}**) increases interest-rate exposure.")

    rev_g = _safe_float(ratios.get("revenue_growth"))
    if rev_g is not None and rev_g < 0:
        pct = rev_g * 100 if -1 <= rev_g <= 1 else rev_g
        points.append(f"**Revenue Contraction:** YoY revenue growth of **{pct:.2f}%** signals demand headwinds.")

    ret_1y = _safe_float(price.get("one_year_return_pct"))
    if ret_1y is not None and ret_1y < 0:
        points.append(f"**Negative 1Y Trend:** Shares declined **{ret_1y:.2f}%** over the past 12 months.")

    vol = _safe_float(tech.get("volatility_pct"))
    if vol is not None and vol > 35:
        points.append(f"**High Annualized Volatility:** **{vol:.1f}%** annualized volatility elevates drawdown risk.")

    if tech.get("signal") == "Bearish":
        points.append(f"**Weak Technical Trend:** Price trend signal is **Bearish** (RSI-14: **{tech.get('rsi_14')}**).")

    if missing:
        points.append(
            f"**Data Completeness Gap:** Missing/N/A metrics ({', '.join(missing[:4])}) require independent filing verification."
        )

    neg_news = [it for it in (news.get("items") or []) if it.get("sentiment") in ("Cautious", "Negative")]
    for it in neg_news[:2]:
        url = it.get("url", "")
        src = it.get("source", "News")
        link = f"([{src}]({url}))" if str(url).startswith("http") else f"({src})"
        points.append(f"**Negative / Cautious Headline:** {it.get('title')} {link}")

    if not points:
        points.append(
            "**Macro & Competitive Risk:** Subject to sector pricing pressure, macroeconomic slowdowns, and FX/rate volatility."
        )

    return {
        "ticker": symbol,
        "points": points,
        "score": min(100, 35 + len(points) * 12),
    }


def run_synthesis_agent(
    bull_result: Dict[str, Any],
    bear_result: Dict[str, Any],
    inputs: Dict[str, Any],
) -> Dict[str, Any]:
    """Compares Bull vs Bear arguments and produces a balanced investment thesis."""
    symbol = bull_result.get("ticker") or bear_result.get("ticker") or "TICKER"
    bull_score = int(bull_result.get("score", 50))
    bear_score = int(bear_result.get("score", 50))
    diff = bull_score - bear_score

    if diff >= 15:
        stance = "Bullish Lean"
    elif diff <= -15:
        stance = "Cautious Lean"
    else:
        stance = "Balanced / Neutral"

    ai_model = inputs.get("ai_model") or "gemini-2.5-flash"
    risk_tone = inputs.get("risk_tone") or "Balanced"

    bull_text = "\n".join(f"- {p}" for p in bull_result.get("points", []))
    bear_text = "\n".join(f"- {p}" for p in bear_result.get("points", []))

    prompt = (
        f"Synthesize a balanced 3-sentence investment thesis for {symbol} "
        f"using a {risk_tone} lens. Weigh ONLY these Bull and Bear points (do not invent numbers):\n"
        f"BULL:\n{bull_text}\n\nBEAR:\n{bear_text}"
    )
    ai_summary, llm_mode = _maybe_gemini(prompt, ai_model=ai_model)

    if not ai_summary:
        ai_summary = (
            f"Weighing **{len(bull_result.get('points', []))} bull factor(s)** (score {bull_score}/100) "
            f"against **{len(bear_result.get('points', []))} bear factor(s)** (score {bear_score}/100), "
            f"the overall posture for **{symbol}** under a **{risk_tone}** lens is **{stance}**. "
            "Investors should monitor upcoming earnings, margin sustainability, and macro sensitivity "
            "alongside the cited valuation multiples and any flagged data gaps."
        )

    return {
        "ticker": symbol,
        "stance": stance,
        "bull_score": bull_score,
        "bear_score": bear_score,
        "summary": ai_summary,
        "llm_mode": llm_mode,
    }
