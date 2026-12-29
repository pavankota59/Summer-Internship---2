"""
Portfolio Analyzer calculations for AlphaAgents.
Uses real yFinance price & sector data only — never fabricates prices.
"""

from typing import List, Dict, Any, Callable
import pandas as pd


def analyze_portfolio(
    holdings: List[Dict[str, Any]],
    fetcher: Callable[[str], Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Analyze a list of holdings [{"ticker": str, "quantity": float}].
    Returns positions table, sector allocation, concentration/volatility risks,
    and weighted historical portfolio curve.
    """
    positions: List[Dict[str, Any]] = []
    errors: List[str] = []
    sector_totals: Dict[str, float] = {}
    price_series_map: Dict[str, pd.Series] = {}

    total_value = 0.0
    total_daily_pnl = 0.0

    for item in holdings:
        sym = (item.get("ticker") or "").strip().upper()
        try:
            qty = float(item.get("quantity", 0))
        except Exception:
            qty = 0.0
        if not sym or qty <= 0:
            continue

        data = fetcher(sym)
        if not data.get("success"):
            errors.append(f"{sym}: {data.get('error', 'Data unavailable')}")
            continue

        details = data.get("company_details") or {}
        price = data.get("price_summary") or {}
        cur_p = price.get("current_price")
        if cur_p in (None, "", "N/A"):
            errors.append(f"{sym}: Current price unavailable")
            continue

        cur_p = float(cur_p)
        value = cur_p * qty
        daily_chg = float(price["daily_change"]) if price.get("daily_change") is not None else 0.0
        daily_pnl = daily_chg * qty
        sector = details.get("sector") or "Other / N/A"
        currency = details.get("currency") or ("INR" if sym.endswith((".NS", ".BO")) else "USD")

        total_value += value
        total_daily_pnl += daily_pnl
        sector_totals[sector] = sector_totals.get(sector, 0.0) + value

        positions.append({
            "ticker": details.get("symbol", sym),
            "name": details.get("name", sym),
            "sector": sector,
            "currency": currency,
            "quantity": qty,
            "price": round(cur_p, 2),
            "value": round(value, 2),
            "daily_change_pct": price.get("daily_change_pct"),
            "daily_pnl": round(daily_pnl, 2),
            "one_year_return_pct": price.get("one_year_return_pct"),
        })

        hist = data.get("price_history") or []
        if hist:
            df_h = pd.DataFrame(hist)
            if "date" in df_h.columns and "close" in df_h.columns:
                df_h["date"] = pd.to_datetime(df_h["date"])
                s = df_h.dropna(subset=["close"]).set_index("date")["close"] * qty
                if not s.empty:
                    price_series_map[sym] = s

    # Compute weights
    for p in positions:
        p["weight_pct"] = round((p["value"] / total_value) * 100.0, 2) if total_value > 0 else 0.0

    sector_allocation = [
        {
            "sector": sec,
            "value": round(val, 2),
            "weight_pct": round((val / total_value) * 100.0, 2) if total_value > 0 else 0.0,
        }
        for sec, val in sorted(sector_totals.items(), key=lambda x: x[1], reverse=True)
    ]

    # Historical portfolio value curve & annualized volatility
    history_curve: List[Dict[str, Any]] = []
    volatility_pct = None
    portfolio_return_pct = None
    if price_series_map:
        df_all = pd.DataFrame(price_series_map).sort_index().ffill().dropna(how="all")
        if not df_all.empty:
            port_val = df_all.sum(axis=1)
            history_curve = [
                {"date": idx.strftime("%Y-%m-%d"), "value": round(float(val), 2)}
                for idx, val in port_val.items()
            ]
            if len(port_val) >= 2 and float(port_val.iloc[0]) > 0:
                portfolio_return_pct = round(
                    ((float(port_val.iloc[-1]) - float(port_val.iloc[0])) / float(port_val.iloc[0])) * 100.0,
                    2,
                )
            rets = port_val.pct_change().dropna()
            if len(rets) >= 5:
                volatility_pct = round(float(rets.std() * (252 ** 0.5) * 100.0), 2)

    # Risk flags (concentration & volatility)
    risks: List[str] = []
    currencies = {p["currency"] for p in positions}
    if len(currencies) > 1:
        risks.append(
            f"**Mixed Currencies ({', '.join(sorted(currencies))}):** Totals sum raw local-currency values without live FX conversion."
        )
    for p in positions:
        if p["weight_pct"] >= 40.0 and len(positions) > 1:
            risks.append(f"**Single-Stock Concentration:** {p['ticker']} represents **{p['weight_pct']:.1f}%** of the portfolio.")
    for s in sector_allocation:
        if s["weight_pct"] >= 60.0 and len(sector_allocation) > 1:
            risks.append(f"**Sector Concentration:** **{s['sector']}** accounts for **{s['weight_pct']:.1f}%** of the portfolio.")
    if volatility_pct is not None and volatility_pct >= 30.0:
        risks.append(f"**Elevated Portfolio Volatility:** Annualized volatility is **{volatility_pct:.1f}%**.")

    return {
        "positions": positions,
        "sector_allocation": sector_allocation,
        "total_value": round(total_value, 2),
        "total_daily_pnl": round(total_daily_pnl, 2),
        "history_curve": history_curve,
        "portfolio_return_pct": portfolio_return_pct,
        "volatility_pct": volatility_pct,
        "risks": risks,
        "errors": errors,
        "currencies": sorted(currencies),
    }
