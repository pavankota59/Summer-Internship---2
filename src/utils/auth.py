"""
Server-side authentication & per-user SQLite persistence for AlphaAgents v2.0.
Uses Python stdlib sqlite3, PBKDF2-HMAC-SHA256 password hashing with per-user salt,
constant-time verification, and expiring server-side session tokens.
"""

import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

_DATA_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    ".alphaagents_data",
)
_DB_PATH = os.path.join(_DATA_DIR, "alphaagents.db")
_PBKDF2_ITERS = 200_000


def _get_conn() -> sqlite3.Connection:
    os.makedirs(_DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(_DB_PATH, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create tables if they do not exist."""
    try:
        with _get_conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    password_hash TEXT NOT NULL,
                    password_salt TEXT NOT NULL,
                    theme TEXT NOT NULL DEFAULT 'Dark',
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    expires_at TEXT NOT NULL,
                    remember_me INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS watchlists (
                    user_id INTEGER NOT NULL,
                    ticker TEXT NOT NULL,
                    added_at TEXT NOT NULL,
                    PRIMARY KEY (user_id, ticker),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS reports (
                    id TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    ticker TEXT NOT NULL,
                    query TEXT,
                    timestamp TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );
            """)
            conn.commit()
    except Exception as exc:
        logger.error(f"Database initialization failed: {exc}")


def _hash_password(password: str, salt_hex: Optional[str] = None) -> Tuple[str, str]:
    if salt_hex is None:
        salt = secrets.token_bytes(16)
        salt_hex = salt.hex()
    else:
        salt = bytes.fromhex(salt_hex)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERS)
    return dk.hex(), salt_hex


def _verify_password(password: str, stored_hash: str, salt_hex: str) -> bool:
    computed, _ = _hash_password(password, salt_hex)
    return hmac.compare_digest(computed, stored_hash)


def _valid_email(email: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", (email or "").strip()))


def validate_password(password: str) -> Optional[str]:
    if not password or len(password) < 8:
        return "Password must be at least 8 characters long."
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        return "Password must include at least one letter and one number."
    return None


def register_user(full_name: str, email: str, password: str, confirm_password: str) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """Register a new user account with validation and duplicate-email protection."""
    init_db()
    name = (full_name or "").strip()
    em = (email or "").strip().lower()

    if len(name) < 2:
        return False, "Please enter your full name (at least 2 characters).", None
    if not _valid_email(em):
        return False, "Please enter a valid email address.", None
    pw_err = validate_password(password)
    if pw_err:
        return False, pw_err, None
    if password != confirm_password:
        return False, "Passwords do not match.", None

    pw_hash, salt_hex = _hash_password(password)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    try:
        with _get_conn() as conn:
            cur = conn.execute(
                "INSERT INTO users (full_name, email, password_hash, password_salt, theme, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (name, em, pw_hash, salt_hex, "Dark", now),
            )
            user_id = cur.lastrowid
            # Seed starter watchlist for new accounts
            for sym in ("INFY.NS", "TCS.NS", "AAPL", "NVDA"):
                conn.execute(
                    "INSERT OR IGNORE INTO watchlists (user_id, ticker, added_at) VALUES (?, ?, ?)",
                    (user_id, sym, now),
                )
            conn.commit()
            return True, "Account created successfully.", {
                "id": user_id,
                "full_name": name,
                "email": em,
                "theme": "Dark",
                "created_at": now,
            }
    except sqlite3.IntegrityError:
        return False, "An account with this email address already exists.", None
    except Exception as exc:
        logger.error(f"Registration error: {exc}")
        return False, "Could not create account due to a database error.", None


def authenticate_user(email: str, password: str, remember_me: bool = False) -> Tuple[bool, str, Optional[Dict[str, Any]], Optional[str]]:
    """Verify credentials and issue an expiring server-side session token."""
    init_db()
    em = (email or "").strip().lower()
    if not em or not password:
        return False, "Please enter both email and password.", None, None

    try:
        with _get_conn() as conn:
            row = conn.execute(
                "SELECT id, full_name, email, password_hash, password_salt, theme, created_at FROM users WHERE email = ?",
                (em,),
            ).fetchone()
            if not row or not _verify_password(password, row["password_hash"], row["password_salt"]):
                return False, "Invalid email or password.", None, None

            token = secrets.token_urlsafe(32)
            ttl_days = 14 if remember_me else 1
            expires = (datetime.now(timezone.utc) + timedelta(days=ttl_days)).isoformat()
            conn.execute(
                "INSERT INTO sessions (token, user_id, expires_at, remember_me) VALUES (?, ?, ?, ?)",
                (token, row["id"], expires, 1 if remember_me else 0),
            )
            conn.commit()
            user = {
                "id": row["id"],
                "full_name": row["full_name"],
                "email": row["email"],
                "theme": row["theme"] or "Dark",
                "created_at": row["created_at"],
            }
            return True, "Signed in.", user, token
    except Exception as exc:
        logger.error(f"Authentication error: {exc}")
        return False, "Authentication service unavailable.", None, None


def validate_session(token: Optional[str]) -> Optional[Dict[str, Any]]:
    """Validate an existing session token and return the user dict if not expired."""
    if not token:
        return None
    init_db()
    try:
        with _get_conn() as conn:
            row = conn.execute(
                """
                SELECT u.id, u.full_name, u.email, u.theme, u.created_at, s.expires_at
                FROM sessions s JOIN users u ON u.id = s.user_id
                WHERE s.token = ?
                """,
                (token,),
            ).fetchone()
            if not row:
                return None
            exp = datetime.fromisoformat(row["expires_at"])
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) >= exp:
                conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
                conn.commit()
                return None
            return {
                "id": row["id"],
                "full_name": row["full_name"],
                "email": row["email"],
                "theme": row["theme"] or "Dark",
                "created_at": row["created_at"],
            }
    except Exception as exc:
        logger.debug(f"Session check failed: {exc}")
        return None


def logout_session(token: Optional[str]) -> None:
    if not token:
        return
    try:
        with _get_conn() as conn:
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            conn.commit()
    except Exception as exc:
        logger.debug(f"Logout error: {exc}")


def update_user_theme(user_id: int, theme: str) -> None:
    try:
        with _get_conn() as conn:
            conn.execute(
                "UPDATE users SET theme = ? WHERE id = ?",
                ("Light" if theme == "Light" else "Dark", user_id),
            )
            conn.commit()
    except Exception as exc:
        logger.debug(f"Theme update failed: {exc}")


def update_user_profile(user_id: int, full_name: str) -> Tuple[bool, str]:
    name = (full_name or "").strip()
    if len(name) < 2:
        return False, "Name must be at least 2 characters."
    try:
        with _get_conn() as conn:
            conn.execute("UPDATE users SET full_name = ? WHERE id = ?", (name, user_id))
            conn.commit()
        return True, "Profile updated."
    except Exception as exc:
        logger.error(f"Profile update error: {exc}")
        return False, "Could not update profile."


def change_user_password(user_id: int, current_password: str, new_password: str, confirm_password: str) -> Tuple[bool, str]:
    pw_err = validate_password(new_password)
    if pw_err:
        return False, pw_err
    if new_password != confirm_password:
        return False, "New passwords do not match."
    try:
        with _get_conn() as conn:
            row = conn.execute(
                "SELECT password_hash, password_salt FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
            if not row or not _verify_password(current_password, row["password_hash"], row["password_salt"]):
                return False, "Current password is incorrect."
            new_hash, new_salt = _hash_password(new_password)
            conn.execute(
                "UPDATE users SET password_hash = ?, password_salt = ? WHERE id = ?",
                (new_hash, new_salt, user_id),
            )
            conn.commit()
        return True, "Password updated successfully."
    except Exception as exc:
        logger.error(f"Password change error: {exc}")
        return False, "Could not update password."


# ── Per-User Watchlist & Private Research Reports ──────────────────────────────
def get_user_watchlist(user_id: int) -> List[str]:
    init_db()
    try:
        with _get_conn() as conn:
            rows = conn.execute(
                "SELECT ticker FROM watchlists WHERE user_id = ? ORDER BY added_at ASC",
                (user_id,),
            ).fetchall()
            return [r["ticker"] for r in rows]
    except Exception:
        return []


def add_user_watchlist(user_id: int, ticker: str) -> None:
    sym = (ticker or "").strip().upper()
    if not sym:
        return
    try:
        with _get_conn() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO watchlists (user_id, ticker, added_at) VALUES (?, ?, ?)",
                (user_id, sym, datetime.now(timezone.utc).isoformat()),
            )
            conn.commit()
    except Exception as exc:
        logger.debug(f"Watchlist add failed: {exc}")


def remove_user_watchlist(user_id: int, ticker: str) -> None:
    try:
        with _get_conn() as conn:
            conn.execute(
                "DELETE FROM watchlists WHERE user_id = ? AND ticker = ?",
                (user_id, ticker.strip().upper()),
            )
            conn.commit()
    except Exception as exc:
        logger.debug(f"Watchlist remove failed: {exc}")


def save_user_report(user_id: int, record: Dict[str, Any]) -> None:
    init_db()
    try:
        compact = json.loads(json.dumps(record, default=str))
        raw_fin = ((compact.get("state") or {}).get("financial_data") or {}).get("raw_data")
        if isinstance(raw_fin, dict) and "price_history" in raw_fin:
            raw_fin["price_history"] = raw_fin["price_history"][-90:]
        with _get_conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO reports (id, user_id, ticker, query, timestamp, payload_json) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    compact["id"],
                    user_id,
                    compact.get("ticker", ""),
                    compact.get("query", ""),
                    compact.get("timestamp", ""),
                    json.dumps(compact, default=str),
                ),
            )
            conn.commit()
    except Exception as exc:
        logger.debug(f"Report save failed: {exc}")


def get_user_reports(user_id: int, limit: int = 25) -> List[Dict[str, Any]]:
    init_db()
    try:
        with _get_conn() as conn:
            rows = conn.execute(
                "SELECT payload_json FROM reports WHERE user_id = ? ORDER BY rowid DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
            out = []
            for r in rows:
                try:
                    out.append(json.loads(r["payload_json"]))
                except Exception:
                    continue
            return out
    except Exception:
        return []


def delete_user_report(user_id: int, report_id: str) -> None:
    try:
        with _get_conn() as conn:
            conn.execute("DELETE FROM reports WHERE user_id = ? AND id = ?", (user_id, report_id))
            conn.commit()
    except Exception as exc:
        logger.debug(f"Report delete failed: {exc}")
