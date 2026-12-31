import yfinance as yf
import pandas as pd
import logging
from datetime import datetime, timezone
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

# Mapping UI timeframe labels to yfinance (period, interval)
TIMEFRAME_MAP = {
    "1D": ("1d", "5m"),
    "1W": ("5d", "30m"),
    "1M": ("1mo", "1d"),
    "6M": ("6mo", "1d"),
    "1Y": ("1y", "1d"),
    "5Y": ("5y", "1wk"),
}


def _history_df_to_records(hist: pd.DataFrame, include_time: bool = False) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    if hist is None or hist.empty:
        return records
    fmt = "%Y-%m-%d %H:%M" if include_time else "%Y-%m-%d"
    for idx, row in hist.iterrows():
        try:
            date_str = idx.strftime(fmt)
        except Exception:
            date_str = str(idx)[:16 if include_time else 10]
        records.append({
            "date": date_str,
            "open": round(float(row["Open"]), 2) if "Open" in row and pd.notna(row["Open"]) else None,
            "high": round(float(row["High"]), 2) if "High" in row and pd.notna(row["High"]) else None,
            "low": round(float(row["Low"]), 2) if "Low" in row and pd.notna(row["Low"]) else None,
            "close": round(float(row["Close"]), 2) if "Close" in row and pd.notna(row["Close"]) else None,
            "volume": int(row["Volume"]) if "Volume" in row and pd.notna(row["Volume"]) else 0,
        })
    return records


def compute_technical_indicators(price_history: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Compute real technical indicators (SMA-20, SMA-50, RSI-14, annualized volatility,
    and trend signal) strictly from historical closing prices.
    """
    if not price_history or len(price_history) < 15:
        return {
            "available": False,
            "sma_20": None,
            "sma_50": None,
            "rsi_14": None,
            "volatility_pct": None,
            "signal": "Insufficient Data",
        }

    closes = pd.Series(
        [float(p["close"]) for p in price_history if p.get("close") is not None],
        dtype=float,
    )
    if len(closes) < 15:
        return {
            "available": False,
            "sma_20": None,
            "sma_50": None,
            "rsi_14": None,
            "volatility_pct": None,
            "signal": "Insufficient Data",
        }

    last_close = float(closes.iloc[-1])
    sma_20 = float(closes.rolling(20).mean().iloc[-1]) if len(closes) >= 20 else None
    sma_50 = float(closes.rolling(50).mean().iloc[-1]) if len(closes) >= 50 else None

    # RSI-14 (Wilder-style simple rolling average)
    delta = closes.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    last_gain = float(gain.iloc[-1])
    last_loss = float(loss.iloc[-1])
    if last_loss == 0:
        rsi_14 = 100.0 if last_gain > 0 else 50.0
    else:
        rs = last_gain / last_loss
        rsi_14 = float(100.0 - (100.0 / (1.0 + rs)))

    # Annualized daily return volatility
    returns = closes.pct_change().dropna()
    volatility_pct = float(returns.std() * (252 ** 0.5) * 100.0) if len(returns) >= 5 else None

    # Explainable signal
    score = 0
    if sma_20 is not None:
        score += 1 if last_close > sma_20 else -1
    if sma_50 is not None:
        score += 1 if last_close > sma_50 else -1
    if sma_20 is not None and sma_50 is not None:
        score += 1 if sma_20 > sma_50 else -1
    if rsi_14 < 30:
        score += 1  # oversold bounce potential
    elif rsi_14 > 70:
        score -= 1  # overbought caution

    if score >= 2:
        signal = "Bullish"
    elif score <= -2:
        signal = "Bearish"
    else:
        signal = "Neutral"

    return {
        "available": True,
        "last_close": round(last_close, 2),
        "sma_20": round(sma_20, 2) if sma_20 is not None else None,
        "sma_50": round(sma_50, 2) if sma_50 is not None else None,
        "rsi_14": round(rsi_14, 1),
        "volatility_pct": round(volatility_pct, 2) if volatility_pct is not None else None,
        "signal": signal,
    }


def fetch_price_history(ticker_symbol: str, timeframe: str = "1Y") -> Dict[str, Any]:
    """
    Fetch real OHLCV history for a requested chart timeframe (1D, 1W, 1M, 6M, 1Y, 5Y).
    """
    period, interval = TIMEFRAME_MAP.get(timeframe.upper(), ("1y", "1d"))
    include_time = timeframe.upper() in ("1D", "1W")
    try:
        ticker = yf.Ticker(ticker_symbol)
        hist = ticker.history(period=period, interval=interval)
        records = _history_df_to_records(hist, include_time=include_time)
        return {
            "success": bool(records),
            "timeframe": timeframe.upper(),
            "interval": interval,
            "records": records,
            "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        }
    except Exception as exc:
        logger.warning(f"Failed to fetch {timeframe} history for {ticker_symbol}: {exc}")
        return {
            "success": False,
            "timeframe": timeframe.upper(),
            "interval": interval,
            "records": [],
            "error": str(exc),
        }


def fetch_financial_data(ticker_symbol: str) -> dict:
    """
    Fetches core financial fundamentals, ratios, technical indicators, and
    1-year historical price summary for a given stock ticker symbol using yfinance.
    """
    fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    try:
        logger.info(f"Initiating financial data fetch for ticker: {ticker_symbol}")
        ticker = yf.Ticker(ticker_symbol)
        # Safely attempt to access info dictionary with fast_info fallback for rate-limited cloud IPs
        info: Dict[str, Any] = {}
        try:
            raw_info = ticker.info
            if isinstance(raw_info, dict):
                info = raw_info
        except Exception as info_err:
            logger.warning(f"ticker.info failed for {ticker_symbol}: {info_err}")

        fast_info: Dict[str, Any] = {}
        try:
            fi = getattr(ticker, "fast_info", None)
            if fi is not None:
                for key in ("last_price", "previous_close", "market_cap", "year_high", "year_low", "currency", "exchange"):
                    try:
                        val = getattr(fi, key, None)
                        if isinstance(val, (int, float, str)) and val != "":
                            fast_info[key] = val
                    except Exception:
                        continue
        except Exception:
            pass

        if not info and not fast_info:
            logger.warning(f"No valid information returned from yfinance for ticker: {ticker_symbol}")
            return {
                "success": False,
                "error": f"No live data found for '{ticker_symbol}'. Please verify the symbol or retry if Yahoo Finance is rate-limiting.",
                "rate_limited": True,
                "fetched_at": fetched_at,
            }

        company_details = {
            "symbol": info.get("symbol") or ticker_symbol,
            "name": info.get("longName") or info.get("shortName") or ticker_symbol,
            "sector": info.get("sector") or "N/A",
            "industry": info.get("industry") or "N/A",
            "country": info.get("country") or "N/A",
            "website": info.get("website") or "",
            "currency": info.get("currency") or fast_info.get("currency") or ("INR" if ticker_symbol.upper().endswith((".NS", ".BO")) else "USD"),
            "exchange": info.get("exchange") or fast_info.get("exchange") or "N/A",
            "employees": info.get("fullTimeEmployees"),
            "business_summary": info.get("longBusinessSummary") or "N/A",
        }

        ratios = {
            "market_cap": info.get("marketCap") or fast_info.get("market_cap"),
            "pe_ratio": info.get("trailingPE") or info.get("forwardPE"),
            "forward_pe": info.get("forwardPE"),
            "eps": info.get("trailingEps") or info.get("forwardEps"),
            "pb_ratio": info.get("priceToBook"),
            "ev_ebitda": info.get("enterpriseToEbitda"),
            "total_revenue": info.get("totalRevenue"),
            "net_income": info.get("netIncomeToCommon"),
            "total_debt": info.get("totalDebt"),
            "total_cash": info.get("totalCash"),
            "free_cashflow": info.get("freeCashflow"),
            "debt_to_equity": info.get("debtToEquity"),
            "profit_margin": info.get("profitMargins"),
            "operating_margin": info.get("operatingMargins"),
            "roe": info.get("returnOnEquity"),
            "revenue_growth": info.get("revenueGrowth"),
            "ebitda_growth": info.get("ebitdaGrowth"),
            "dividend_yield": info.get("dividendYield"),
            "beta": info.get("beta"),
        }

        price_summary: Dict[str, Any] = {}
        price_history: List[Dict[str, Any]] = []
        try:
            hist = ticker.history(period="1y")
            if not hist.empty:
                current_price = info.get("currentPrice") or info.get("regularMarketPrice")
                if not current_price:
                    current_price = float(hist["Close"].iloc[-1])
                else:
                    current_price = float(current_price)

                prev_close = info.get("previousClose") or info.get("regularMarketPreviousClose")
                if prev_close is None and len(hist) >= 2:
                    prev_close = float(hist["Close"].iloc[-2])
                elif prev_close is not None:
                    prev_close = float(prev_close)

                daily_change = round(current_price - prev_close, 2) if prev_close else None
                daily_change_pct = (
                    round(((current_price - prev_close) / prev_close) * 100.0, 2)
                    if prev_close and prev_close != 0
                    else None
                )

                price_summary = {
                    "current_price": current_price,
                    "previous_close": prev_close,
                    "daily_change": daily_change,
                    "daily_change_pct": daily_change_pct,
                    "fifty_two_week_high": float(hist["High"].max()),
                    "fifty_two_week_low": float(hist["Low"].min()),
                    "one_year_return_pct": float(
                        ((hist["Close"].iloc[-1] - hist["Close"].iloc[0]) / hist["Close"].iloc[0]) * 100
                    ),
                }
                price_history = _history_df_to_records(hist, include_time=False)
            else:
                logger.warning(f"History dataframe was empty for ticker: {ticker_symbol}")
                cur_p = info.get("currentPrice") or fast_info.get("last_price") or "N/A"
                prev_c = info.get("previousClose") or fast_info.get("previous_close") or "N/A"
                price_summary = {
                    "current_price": cur_p,
                    "previous_close": prev_c,
                    "daily_change": None,
                    "daily_change_pct": None,
                    "fifty_two_week_high": info.get("fiftyTwoWeekHigh") or fast_info.get("year_high") or "N/A",
                    "fifty_two_week_low": info.get("fiftyTwoWeekLow") or fast_info.get("year_low") or "N/A",
                    "one_year_return_pct": "N/A",
                }
        except Exception as hist_err:
            logger.error(f"Failed to fetch historical pricing for {ticker_symbol}: {hist_err}")
            cur_p = info.get("currentPrice") or fast_info.get("last_price") or "N/A"
            prev_c = info.get("previousClose") or fast_info.get("previous_close") or "N/A"
            price_summary = {
                "current_price": cur_p,
                "previous_close": prev_c,
                "daily_change": None,
                "daily_change_pct": None,
                "fifty_two_week_high": info.get("fiftyTwoWeekHigh") or fast_info.get("year_high") or "N/A",
                "fifty_two_week_low": info.get("fiftyTwoWeekLow") or fast_info.get("year_low") or "N/A",
                "one_year_return_pct": "N/A",
            }

        technicals = compute_technical_indicators(price_history)

        return {
            "success": True,
            "source_mode": "live",
            "fetched_at": fetched_at,
            "company_details": company_details,
            "ratios": ratios,
            "price_summary": price_summary,
            "price_history": price_history,
            "technicals": technicals,
        }
    except Exception as e:
        logger.error(f"Critical error fetching data for {ticker_symbol}: {e}", exc_info=True)
        return {
            "success": False,
            "error": f"Critical retrieval error: {str(e)}",
            "fetched_at": fetched_at,
        }
