"""
Zero-dependency pure-Python Excel (.xlsx) exporter for AlphaAgents.
Creates a valid multi-sheet OpenXML SpreadsheetML workbook using stdlib zipfile.
"""

import io
import zipfile
from typing import Dict, Any, List
from xml.sax.saxutils import escape


def _col_letter(idx: int) -> str:
    """Convert 1-based column index to Excel column letters (1 -> A, 27 -> AA)."""
    out = ""
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        out = chr(65 + rem) + out
    return out


def _cell_xml(row_idx: int, col_idx: int, value: Any, is_header: bool = False) -> str:
    ref = f"{_col_letter(col_idx)}{row_idx}"
    style = ' s="1"' if is_header else ""
    if value is None or value == "":
        return f'<c r="{ref}"{style}/>'
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f'<c r="{ref}"{style}><v>{value}</v></c>'
    txt = escape(str(value))
    return f'<c r="{ref}" t="inlineStr"{style}><is><t xml:space="preserve">{txt}</t></is></c>'


def _sheet_xml(rows: List[List[Any]]) -> bytes:
    body_rows: List[str] = []
    for r_idx, row in enumerate(rows, start=1):
        is_hdr = r_idx == 1
        cells = "".join(_cell_xml(r_idx, c_idx, val, is_header=is_hdr) for c_idx, val in enumerate(row, start=1))
        body_rows.append(f'<row r="{r_idx}">{cells}</row>')
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheetData>'
        + "".join(body_rows)
        + '</sheetData></worksheet>'
    )
    return xml.encode("utf-8")


def build_xlsx_bytes(sheets: List[tuple[str, List[List[Any]]]]) -> bytes:
    """Build a valid multi-sheet .xlsx workbook from [(sheet_name, rows), ...]."""
    safe_sheets = []
    used_names = set()
    for name, rows in sheets:
        clean = "".join(ch for ch in name if ch not in r'[]:*?/\\')[:31] or "Sheet"
        base = clean
        n = 2
        while clean in used_names:
            clean = f"{base[:28]}_{n}"
            n += 1
        used_names.add(clean)
        safe_sheets.append((clean, rows or [["No data"]]))

    content_types_parts = [
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
    ]
    workbook_sheets = []
    rels_parts = [
        '<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
    ]
    for i, (name, _) in enumerate(safe_sheets, start=1):
        content_types_parts.append(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )
        workbook_sheets.append(f'<sheet name="{escape(name)}" sheetId="{i}" r:id="rId{i}"/>')
        rels_parts.append(
            f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
        )

    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        + "".join(content_types_parts)
        + '</Types>'
    ).encode("utf-8")

    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    ).encode("utf-8")

    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets>' + "".join(workbook_sheets) + '</sheets></workbook>'
    ).encode("utf-8")

    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(rels_parts) + '</Relationships>'
    ).encode("utf-8")

    # Minimal clean style sheet (style 0 = regular, style 1 = bold header with soft blue fill)
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2">'
        '<font><sz val="10"/><name val="Calibri"/></font>'
        '<font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
        '</fonts>'
        '<fills count="3">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF1A3A6E"/></patternFill></fill>'
        '</fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
        '</cellXfs>'
        '</styleSheet>'
    ).encode("utf-8")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        zf.writestr("xl/styles.xml", styles_xml)
        for i, (_, rows) in enumerate(safe_sheets, start=1):
            zf.writestr(f"xl/worksheets/sheet{i}.xml", _sheet_xml(rows))
    return buf.getvalue()


def generate_report_excel(run_record: Dict[str, Any]) -> bytes:
    """Export a complete AlphaAgents research run into a multi-sheet .xlsx workbook."""
    state = run_record.get("state") or {}
    ticker = run_record.get("ticker", "UNKNOWN")
    fin_wrap = state.get("financial_data") or {}
    raw_fin = fin_wrap.get("raw_data") or {}
    details = raw_fin.get("company_details") or {}
    ratios = raw_fin.get("ratios") or {}
    price = raw_fin.get("price_summary") or {}
    tech = raw_fin.get("technicals") or {}
    history = raw_fin.get("price_history") or []
    news_items = (state.get("news_data") or {}).get("items") or []
    bull_pts = (state.get("bull_case") or {}).get("points") or []
    bear_pts = (state.get("bear_case") or {}).get("points") or []
    synth = state.get("synthesis") or {}
    refs = state.get("references") or []
    health = run_record.get("source_health") or {}
    cfg = run_record.get("config") or {}

    summary_rows = [
        ["Field", "Value"],
        ["Ticker", ticker],
        ["Company", details.get("name", ticker)],
        ["Sector", details.get("sector", "N/A")],
        ["Industry", details.get("industry", "N/A")],
        ["Currency", details.get("currency", "N/A")],
        ["Data Fetched At", raw_fin.get("fetched_at", run_record.get("timestamp", ""))],
        ["Report Depth", cfg.get("report_depth", "")],
        ["Risk Tone", cfg.get("risk_tone", "")],
        ["News Lookback (Days)", cfg.get("news_lookback_days", 7)],
        ["Critic Verdict", state.get("critic_verdict", "")],
        ["Bull/Bear Synthesis Stance", synth.get("stance", "")],
        ["yFinance Status", health.get("yFinance", "")],
        ["Tavily Status", health.get("Tavily", "")],
        ["NewsAPI Status", health.get("NewsAPI", "")],
        ["Gemini Status", health.get("Gemini", "")],
    ]

    fin_rows = [
        ["Metric", "Value"],
        ["Current Price", price.get("current_price", "N/A")],
        ["Previous Close", price.get("previous_close", "N/A")],
        ["Daily Change", price.get("daily_change", "N/A")],
        ["Daily Change (%)", price.get("daily_change_pct", "N/A")],
        ["52W High", price.get("fifty_two_week_high", "N/A")],
        ["52W Low", price.get("fifty_two_week_low", "N/A")],
        ["1Y Return (%)", price.get("one_year_return_pct", "N/A")],
        ["Market Cap", ratios.get("market_cap", "N/A")],
        ["Trailing P/E", ratios.get("pe_ratio", "N/A")],
        ["EPS", ratios.get("eps", "N/A")],
        ["Price-to-Book", ratios.get("pb_ratio", "N/A")],
        ["EV/EBITDA", ratios.get("ev_ebitda", "N/A")],
        ["Total Revenue", ratios.get("total_revenue", "N/A")],
        ["Net Profit", ratios.get("net_income", "N/A")],
        ["Total Debt", ratios.get("total_debt", "N/A")],
        ["Debt-to-Equity", ratios.get("debt_to_equity", "N/A")],
        ["Operating Margin", ratios.get("operating_margin", "N/A")],
        ["Profit Margin", ratios.get("profit_margin", "N/A")],
        ["Revenue Growth (YoY)", ratios.get("revenue_growth", "N/A")],
        ["Dividend Yield", ratios.get("dividend_yield", "N/A")],
        ["SMA-20", tech.get("sma_20", "N/A")],
        ["SMA-50", tech.get("sma_50", "N/A")],
        ["RSI-14", tech.get("rsi_14", "N/A")],
        ["Annualized Volatility (%)", tech.get("volatility_pct", "N/A")],
        ["Technical Signal", tech.get("signal", "N/A")],
    ]

    hist_rows = [["Date", "Open", "High", "Low", "Close", "Volume"]]
    for p in history:
        hist_rows.append([p.get("date"), p.get("open"), p.get("high"), p.get("low"), p.get("close"), p.get("volume")])

    news_rows = [["Title", "Source", "Date", "Relevance", "Sentiment", "URL"]]
    for it in news_items:
        news_rows.append([it.get("title"), it.get("source"), it.get("date"), it.get("relevance"), it.get("sentiment"), it.get("url")])

    bb_rows = [["Side", "Point"]]
    for p in bull_pts:
        bb_rows.append(["Bull", p.replace("**", "")])
    for p in bear_pts:
        bb_rows.append(["Bear", p.replace("**", "")])
    if synth.get("summary"):
        bb_rows.append(["Synthesis", synth["summary"].replace("**", "")])

    ref_rows = [["Channel", "Source", "Title", "Date", "URL"]]
    for r in refs:
        ref_rows.append([r.get("channel"), r.get("source"), r.get("title"), r.get("date"), r.get("url")])

    return build_xlsx_bytes([
        ("Summary", summary_rows),
        ("Financials", fin_rows),
        ("Price History", hist_rows),
        ("News & Sentiment", news_rows),
        ("Bull vs Bear", bb_rows),
        ("References", ref_rows),
    ])
