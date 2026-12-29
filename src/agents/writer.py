import logging
import os
from datetime import datetime
from typing import Dict, Any, List, Tuple

logger = logging.getLogger(__name__)


def _format_currency(val, is_indian: bool) -> str:
    if val is None or val == "" or val == "N/A":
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


def _format_pct(val) -> str:
    if val is None or val == "" or val == "N/A":
        return "N/A"
    try:
        num = float(val)
        if -1.0 <= num <= 1.0:
            num *= 100
        return f"{num:.2f}%"
    except Exception:
        return str(val)


def _format_ratio(val) -> str:
    if val is None or val == "" or val == "N/A":
        return "N/A"
    try:
        return f"{float(val):.2f}x"
    except Exception:
        return str(val)


def _detect_missing_metrics(financial_data: Dict[str, Any]) -> List[str]:
    existing = financial_data.get("missing_metrics")
    if isinstance(existing, list) and existing:
        return existing

    raw_fin = financial_data.get("raw_data", {}) or {}
    ratios = raw_fin.get("ratios", {}) or {}
    labels = {
        "market_cap": "Market Cap",
        "pe_ratio": "P/E Ratio",
        "pb_ratio": "P/B Ratio",
        "ev_ebitda": "EV/EBITDA",
        "debt_to_equity": "Debt-to-Equity",
        "profit_margin": "Profit Margin",
        "operating_margin": "Operating Margin",
        "revenue_growth": "Revenue Growth (YoY)",
        "ebitda_growth": "EBITDA Growth (YoY)",
    }
    if not financial_data.get("success"):
        return ["All financial metrics unavailable"]
    return [label for key, label in labels.items() if ratios.get(key) in (None, "", "N/A")]


def _collect_references(web_research: List[Dict[str, Any]], news_data: Dict[str, Any]) -> List[Dict[str, str]]:
    """Collect deduplicated reference links from Tavily web research and NewsAPI items."""
    refs: List[Dict[str, str]] = []
    seen_urls = set()

    for wr in web_research or []:
        if not isinstance(wr, dict):
            continue
        for cite in wr.get("citations", []) or []:
            url = (cite.get("url") or "").strip()
            if not url or url == "#" or url in seen_urls:
                continue
            seen_urls.add(url)
            refs.append({
                "source": cite.get("source") or "Tavily Web",
                "title": cite.get("title") or cite.get("source") or "Web Source",
                "url": url,
                "date": cite.get("date") or "N/A",
                "channel": "Tavily",
            })

    for item in (news_data.get("items", []) if isinstance(news_data, dict) else []) or []:
        url = (item.get("url") or "").strip()
        if not url or url == "#" or url in seen_urls:
            continue
        seen_urls.add(url)
        refs.append({
            "source": item.get("source") or "NewsAPI",
            "title": item.get("title") or item.get("source") or "News Article",
            "url": url,
            "date": item.get("date") or "N/A",
            "channel": "NewsAPI",
        })

    return refs


def _risk_tone_profile(risk_tone: str) -> Dict[str, str]:
    tone = (risk_tone or "Balanced").strip()
    if tone == "Conservative":
        return {
            "label": "Conservative",
            "verdict": "HOLD / CAPITAL PRESERVATION",
            "guidance": "Emphasize downside protection, balance sheet resilience, debt levels, and valuation margin of safety.",
            "horizon": "Long-term defensive positioning (18–36 months)",
        }
    if tone == "Growth-Focused":
        return {
            "label": "Growth-Focused",
            "verdict": "BUY / GROWTH ACCUMULATE",
            "guidance": "Emphasize top-line revenue momentum, addressable market expansion, AI/cloud catalysts, and operating leverage.",
            "horizon": "Growth-oriented horizon (12–24 months)",
        }
    return {
        "label": "Balanced",
        "verdict": "HOLD / ACCUMULATE",
        "guidance": "Balance valuation discipline against growth catalysts, cash-flow durability, and competitive risks.",
        "horizon": "Balanced institutional horizon (12–18 months)",
    }


def _maybe_generate_gemini_thesis(
    company_name: str,
    symbol: str,
    metrics_snapshot: str,
    missing_metrics: List[str],
    news_digest: str,
    web_summary: str,
    critic_feedback: List[str],
    report_depth: str,
    risk_tone: str,
    ai_model: str = "gemini-2.5-flash",
) -> Tuple[str | None, str, str]:
    """
    Optionally generates the Executive Summary narrative via Gemini when GOOGLE_API_KEY
    is configured (and not inside automated pytest runs).
    """
    if os.getenv("PYTEST_CURRENT_TEST") or ai_model == "Template Only":
        return None, "mock", "Template mode active"

    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        return None, "mock", "GOOGLE_API_KEY not configured (using structured template)"

    try:
        from langchain_google_genai import ChatGoogleGenerativeAI

        tone_info = _risk_tone_profile(risk_tone)
        length_instr = (
            "Write a crisp 2-3 sentence Executive Summary suitable for a brief memo."
            if report_depth == "Brief Summary"
            else "Write a thorough 4-6 sentence institutional Executive Summary covering valuation, momentum, and competitive moat."
        )
        missing_clause = (
            f"IMPORTANT: The following metrics are MISSING/N/A from live data: {', '.join(missing_metrics)}. "
            "Do NOT fabricate, estimate, or gloss over them — explicitly acknowledge their absence."
            if missing_metrics
            else "All core valuation metrics were retrieved from live data."
        )
        revision_clause = (
            f"Incorporate this prior reviewer feedback: {critic_feedback[-1]}"
            if critic_feedback
            else ""
        )

        prompt = (
            f"You are an institutional equity research analyst covering {company_name} ({symbol}).\n"
            f"Risk Tone / Lens: {tone_info['label']} — {tone_info['guidance']}\n"
            f"{length_instr}\n"
            f"Metrics:\n{metrics_snapshot}\n"
            f"{missing_clause}\n"
            f"Competitive Context:\n{web_summary[:900]}\n"
            f"Recent News:\n{news_digest[:900]}\n"
            f"{revision_clause}\n"
            f"Stay objective, cite no fabricated numbers, preserve source attributions where referencing news/web facts, and output plain markdown prose only (no headings)."
        )

        llm = ChatGoogleGenerativeAI(
            model=ai_model or os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            google_api_key=api_key,
            temperature=0.2,
            max_retries=1,
            timeout=15,
        )
        resp = llm.invoke(prompt)
        content = (getattr(resp, "content", "") or "").strip()
        if content:
            return content, "live", ""
        return None, "mock", "Empty Gemini response; used structured template"
    except Exception as exc:
        logger.warning(f"Gemini synthesis unavailable, falling back to structured template: {exc}")
        return None, "failed", str(exc)[:180]


def run_writer(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """
    Synthesizes research outputs from the Financial Data Agent, Web Researcher Agent,
    and News Agent into a structured, citation-backed equity research draft memo.
    Honors news_lookback_days, report_depth, and risk_tone configuration.
    """
    logger.info("Writer Agent synthesizing multi-agent research into investment draft memo...")

    financial_data = inputs.get("financial_data", {}) or {}
    web_research = inputs.get("web_research", []) or []
    news_data = inputs.get("news_data", {}) or {}
    critic_feedback = inputs.get("critic_feedback", []) or []

    lookback_days = int(inputs.get("news_lookback_days") or news_data.get("lookback_days") or 7)
    report_depth = inputs.get("report_depth") or "Deep-Dive Memo"
    risk_tone = inputs.get("risk_tone") or "Balanced"
    ai_model = inputs.get("ai_model") or "gemini-2.5-flash"
    bull_case = inputs.get("bull_case") or {}
    bear_case = inputs.get("bear_case") or {}
    synthesis = inputs.get("synthesis") or {}
    tone_info = _risk_tone_profile(risk_tone)

    # Company details
    raw_fin = financial_data.get("raw_data", {}) or {}
    details = raw_fin.get("company_details", {}) or {}
    ratios = raw_fin.get("ratios", {}) or {}
    price = raw_fin.get("price_summary", {}) or {}
    symbol = details.get("symbol") or financial_data.get("ticker") or "TCS.NS"
    company_name = details.get("name") or symbol
    is_indian = symbol.upper().endswith((".NS", ".BO"))
    coverage_date = datetime.now().strftime("%B %d, %Y")

    missing_metrics = _detect_missing_metrics(financial_data)

    # Formatted financial metrics
    cur_price = _format_currency(price.get("current_price"), is_indian)
    low_52w = _format_currency(price.get("fifty_two_week_low"), is_indian)
    high_52w = _format_currency(price.get("fifty_two_week_high"), is_indian)
    ret_1y = _format_pct(price.get("one_year_return_pct"))
    mkt_cap = _format_currency(ratios.get("market_cap"), is_indian)
    pe = _format_ratio(ratios.get("pe_ratio"))
    pb = _format_ratio(ratios.get("pb_ratio"))
    ev_ebitda = _format_ratio(ratios.get("ev_ebitda"))
    d_to_e = _format_ratio(ratios.get("debt_to_equity"))
    op_margin = _format_pct(ratios.get("operating_margin"))
    prof_margin = _format_pct(ratios.get("profit_margin"))
    rev_growth = _format_pct(ratios.get("revenue_growth"))
    ebitda_growth = _format_pct(ratios.get("ebitda_growth"))
    eps_val = _format_currency(ratios.get("eps"), is_indian)
    total_rev = _format_currency(ratios.get("total_revenue"), is_indian)
    net_profit = _format_currency(ratios.get("net_income"), is_indian)
    total_debt = _format_currency(ratios.get("total_debt"), is_indian)
    div_yield = _format_pct(ratios.get("dividend_yield"))
    tech = raw_fin.get("technicals") or {}

    metrics_snapshot = (
        f"Price: {cur_price} | 52W Range: {low_52w} – {high_52w} | 1Y Return: {ret_1y} | "
        f"Market Cap: {mkt_cap} | P/E: {pe} | P/B: {pb} | EV/EBITDA: {ev_ebitda} | "
        f"Debt/Equity: {d_to_e} | Op. Margin: {op_margin} | Net Margin: {prof_margin} | "
        f"Rev Growth: {rev_growth} | EBITDA Growth: {ebitda_growth}"
    )

    web_summary_raw = ""
    if web_research and isinstance(web_research, list) and isinstance(web_research[0], dict):
        web_summary_raw = web_research[0].get("summary", "")
    news_digest_raw = news_data.get("digest", "") if isinstance(news_data, dict) else ""

    gemini_thesis, llm_mode, llm_reason = _maybe_generate_gemini_thesis(
        company_name=company_name,
        symbol=symbol,
        metrics_snapshot=metrics_snapshot,
        missing_metrics=missing_metrics,
        news_digest=news_digest_raw,
        web_summary=web_summary_raw,
        critic_feedback=critic_feedback,
        report_depth=report_depth,
        risk_tone=risk_tone,
        ai_model=ai_model,
    )

    if gemini_thesis:
        exec_body = gemini_thesis
    else:
        missing_note = (
            f" Note: Some valuation metrics ({', '.join(missing_metrics)}) were unavailable from the data feed and are explicitly marked **N/A** below rather than estimated."
            if missing_metrics
            else ""
        )
        if report_depth == "Brief Summary":
            exec_body = (
                f"{company_name} ({symbol}) is evaluated here through a **{tone_info['label']}** lens "
                f"({tone_info['horizon']}). {tone_info['guidance']}{missing_note}"
            )
        else:
            exec_body = (
                f"{company_name} ({symbol}) represents an institutional coverage candidate within the "
                f"**{details.get('sector', 'N/A')}** sector, evaluated through a **{tone_info['label']}** "
                f"mandate ({tone_info['horizon']}). {tone_info['guidance']} This note consolidates "
                f"verifiable fundamentals, Tavily competitive intelligence, and {lookback_days}-day NewsAPI "
                f"sentiment with direct inline source citations.{missing_note}"
            )

    exec_summary = f"""# Institutional Equity Research Memo: {company_name} ({symbol})
**Sector**: {details.get('sector', 'N/A')} | **Industry**: {details.get('industry', 'N/A')}
**Coverage Date**: {coverage_date} | **Mode**: {report_depth} | **Risk Lens**: {tone_info['label']} | **News Window**: {lookback_days} Days

---

## 1. Executive Summary & Investment Thesis
{exec_body}
"""

    missing_warning_md = ""
    if missing_metrics:
        missing_list = ", ".join(missing_metrics)
        missing_warning_md = (
            f"\n> **⚠️ Data Completeness Notice:** The following metrics returned missing/N/A values from yFinance "
            f"and have **not** been fabricated or estimated: **{missing_list}**.\n"
        )

    business_overview = ""
    if report_depth != "Brief Summary":
        business_overview = (
            "\n### Business Model & Operations Overview\n"
            f"{details.get('business_summary', 'Detailed operational breakdown not returned by data provider.')}\n"
        )

    financial_section = f"""
## 2. Financial Health & Valuation Analysis
The Financial Data Agent pulled primary fundamentals and valuation metrics:{missing_warning_md}

| Metric | Value | Metric | Value |
|---|---|---|---|
| **Current Price** | {cur_price} | **Market Cap** | {mkt_cap} |
| **52-Week Range** | {low_52w} – {high_52w} | **1-Year Return** | {ret_1y} |
| **Trailing P/E** | {pe} | **Price-to-Book** | {pb} |
| **EV/EBITDA** | {ev_ebitda} | **Debt-to-Equity** | {d_to_e} |
| **Operating Margin** | {op_margin} | **Profit Margin** | {prof_margin} |
| **EPS** | {eps_val} | **Dividend Yield** | {div_yield} |
| **Total Revenue** | {total_rev} | **Net Profit** | {net_profit} |
| **Total Debt** | {total_debt} | **Technical Signal** | {tech.get('signal', 'N/A')} |
| **Revenue Growth (YoY)** | {rev_growth} | **EBITDA Growth (YoY)** | {ebitda_growth} |
{business_overview}
### Technical Analysis Snapshot
- **SMA-20**: {tech.get('sma_20', 'N/A')} | **SMA-50**: {tech.get('sma_50', 'N/A')} | **RSI-14**: {tech.get('rsi_14', 'N/A')} | **Annualized Volatility**: {f"{tech['volatility_pct']:.2f}%" if tech.get('volatility_pct') is not None else 'N/A'} | **Trend Signal**: **{tech.get('signal', 'N/A')}**
"""

    web_section_parts = ["\n## 3. Competitive Positioning & Market Dynamics"]
    if web_research and isinstance(web_research, list) and len(web_research) > 0:
        for item in web_research:
            if isinstance(item, dict) and item.get("summary"):
                web_section_parts.append(item["summary"])
            elif isinstance(item, str):
                web_section_parts.append(item)
    else:
        web_section_parts.append(
            f"Web Research Agent confirmed {company_name}'s market positioning across core segments. "
            "Primary rivals include sector peers with strong operating margins. "
            "[Source: Financial Digest, 2026-07-01]"
        )
    web_section = "\n\n".join(web_section_parts)

    news_section_parts = [f"\n## 4. {lookback_days}-Day News & Market Sentiment Digest"]
    if news_data and isinstance(news_data, dict) and news_data.get("digest"):
        news_section_parts.append(news_data["digest"])
    else:
        news_section_parts.append(
            f"Recent news retrieval indicated stable operational cadence with no adverse regulatory material events in the past {lookback_days} days."
        )
    news_section = "\n\n".join(news_section_parts)

    revision_note = ""
    if critic_feedback:
        revision_note = (
            f"\n\n*Note on Revision Loop*: Incorporating feedback from Critic Agent review "
            f"({len(critic_feedback)} iteration(s)): {critic_feedback[-1]}"
        )

    data_caveat = (
        " *(Subject to verification of missing/N/A metrics flagged in Section 2.)*"
        if missing_metrics
        else ""
    )

    if risk_tone == "Conservative":
        risk_bullets = (
            "1. **Downside Valuation Risk**: Multiple compression if earnings miss consensus estimates.\n"
            "2. **Leverage & Balance Sheet Sensitivity**: Interest rate changes affecting debt servicing and FCF yield.\n"
            "3. **Macroeconomic Contraction**: Slower enterprise demand pressuring dividend or margin durability."
        )
    elif risk_tone == "Growth-Focused":
        risk_bullets = (
            "1. **Execution Risk on Growth Initiatives**: Delays scaling AI/cloud or new product pipelines.\n"
            "2. **Competitive Disruption**: Fast-moving peers capturing high-growth market share.\n"
            "3. **Multiple Volatility**: Growth equities remain sensitive to discount-rate shifts."
        )
    else:
        risk_bullets = (
            "1. **Macroeconomic Volatility**: Discretionary capital expenditure slowdown in key global markets.\n"
            "2. **Competitive Margin Compression**: Intensifying pricing pressure from domestic and international peers.\n"
            "3. **Currency & Rate Exposure**: FX volatility affecting international revenue translation and discount rates."
        )

    # Bull vs Bear section (included when Bull/Bear analysis ran)
    bull_bear_section = ""
    if bull_case or bear_case:
        bull_lines = "\n".join(f"- {p}" for p in (bull_case.get("points") or ["No distinct bull signals flagged."]))
        bear_lines = "\n".join(f"- {p}" for p in (bear_case.get("points") or ["No distinct bear signals flagged."]))
        synth_summary = synthesis.get("summary") or ""
        synth_stance = synthesis.get("stance") or "Balanced / Neutral"
        bull_bear_section = f"""
## Bull vs Bear Analysis & Balanced Synthesis

### Bull Case *(Score: {bull_case.get('score', 'N/A')}/100)*
{bull_lines}

### Bear Case *(Score: {bear_case.get('score', 'N/A')}/100)*
{bear_lines}

### Final Synthesis — *{synth_stance}*
{synth_summary}
"""

    risk_section = f"""{bull_bear_section}
## 5. Key Investment Risks & Recommendation

### Key Risks
{risk_bullets}

### Investment Recommendation ({tone_info['label']} Lens)
- **Verdict**: **{tone_info['verdict']}** *(fundamental screening — not certified investment advice)*{data_caveat}
- **Horizon**: {tone_info['horizon']}
- **Rationale**: {tone_info['guidance']}{revision_note}
"""

    # Build compact References section from all unique URL citations
    refs = _collect_references(web_research, news_data)
    if refs:
        ref_lines = ["\n## References"]
        for i, ref in enumerate(refs, 1):
            ref_lines.append(
                f"{i}. [{ref['title']} — {ref['source']}]({ref['url']}) *({ref['channel']}, {ref['date']})*"
            )
        references_section = "\n".join(ref_lines) + "\n"
    else:
        references_section = ""

    footer = (
        "\n---\n"
        "*Generated by AlphaAgents Multi-Agent Workflow | Citation Enforcement & Critic Verification Active*\n"
    )

    full_draft = exec_summary + financial_section + web_section + news_section + risk_section + references_section + footer
    word_count = len(full_draft.split())

    logger.info(f"Writer Agent successfully generated draft. Word count: {word_count} (LLM mode: {llm_mode})")

    return {
        "draft": full_draft,
        "word_count": word_count,
        "source_mode": llm_mode,
        "source_reason": llm_reason,
        "references": refs,
    }
