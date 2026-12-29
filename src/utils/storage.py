"""
Lightweight local JSON persistence for AlphaAgents Watchlist and saved report index.
Never stores API keys or credentials. Gracefully no-ops if filesystem is read-only.
"""

import json
import logging
import os
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

_DATA_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    ".alphaagents_data",
)
_WATCHLIST_FILE = os.path.join(_DATA_DIR, "watchlist.json")
_HISTORY_FILE = os.path.join(_DATA_DIR, "history.json")


def _ensure_dir() -> bool:
    try:
        os.makedirs(_DATA_DIR, exist_ok=True)
        return True
    except Exception as exc:
        logger.debug(f"Could not create persistence dir: {exc}")
        return False


def load_watchlist() -> List[str]:
    try:
        if os.path.exists(_WATCHLIST_FILE):
            with open(_WATCHLIST_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return [str(x).upper() for x in data if str(x).strip()]
    except Exception as exc:
        logger.debug(f"Failed loading watchlist: {exc}")
    return ["INFY.NS", "TCS.NS", "AAPL", "NVDA"]


def save_watchlist(tickers: List[str]) -> None:
    if not _ensure_dir():
        return
    try:
        cleaned = list(dict.fromkeys(str(t).strip().upper() for t in tickers if str(t).strip()))
        with open(_WATCHLIST_FILE, "w", encoding="utf-8") as f:
            json.dump(cleaned, f, indent=2)
    except Exception as exc:
        logger.debug(f"Failed saving watchlist: {exc}")


def load_saved_history(limit: int = 20) -> List[Dict[str, Any]]:
    try:
        if os.path.exists(_HISTORY_FILE):
            with open(_HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return data[:limit]
    except Exception as exc:
        logger.debug(f"Failed loading report history: {exc}")
    return []


def save_history_record(record: Dict[str, Any], limit: int = 20) -> None:
    if not _ensure_dir():
        return
    try:
        existing = load_saved_history(limit=limit)
        # Strip lengthy price_history from persisted disk cache to keep file small
        compact = json.loads(json.dumps(record, default=str))
        raw_fin = ((compact.get("state") or {}).get("financial_data") or {}).get("raw_data")
        if isinstance(raw_fin, dict) and "price_history" in raw_fin:
            raw_fin["price_history"] = raw_fin["price_history"][-60:]
        existing = [r for r in existing if r.get("id") != compact.get("id")]
        existing.insert(0, compact)
        with open(_HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(existing[:limit], f, indent=2, default=str)
    except Exception as exc:
        logger.debug(f"Failed saving report history: {exc}")
