"""
Server-side authentication & per-user persistence for AlphaAgents v2.0.
Supports:
  1. Persistent PostgreSQL when DATABASE_URL is set (recommended for Streamlit Community Cloud)
  2. Local SQLite fallback when DATABASE_URL is not configured

Security: PBKDF2-HMAC-SHA256 password hashing (200,000 iterations) with per-user
16-byte random salt, constant-time verification, and expiring server-side session tokens.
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


def _database_url() -> str:
    return (os.getenv("DATABASE_URL") or "").strip()


def _use_postgres() -> bool:
    url = _database_url()
    return url.startswith("postgres://") or url.startswith("postgresql://")


def get_storage_backend() -> str:
    """Return human-readable active storage backend name."""
    if _use_postgres():
        return "PostgreSQL (persistent)"
    return "Local SQLite"


def _pg_conn():
    import psycopg2
    import psycopg2.extras

    url = _database_url()
    # SQLAlchemy-style postgres:// -> postgresql:// for psycopg2 compatibility
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    return psycopg2.connect(url, connect_timeout=10, cursor_factory=psycopg2.extras.RealDictCursor)


def _sqlite_conn() -> sqlite3.Connection:
    os.makedirs(_DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(_DB_PATH, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create tables if they do not exist in the active backend."""
    try:
        if _use_postgres():
            with _pg_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        CREATE TABLE IF NOT EXISTS users (
                            id SERIAL PRIMARY KEY,
                            full_name TEXT NOT NULL,
                            email TEXT NOT NULL UNIQUE,
                            password_hash TEXT NOT NULL,
                            password_salt TEXT NOT NULL,
                            theme TEXT NOT NULL DEFAULT 'Dark',
                            created_at TEXT NOT NULL
                        );
                    """)
                    cur.execute("""
                        CREATE TABLE IF NOT EXISTS sessions (
                            token TEXT PRIMARY KEY,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            expires_at TEXT NOT NULL,
                            remember_me INTEGER NOT NULL DEFAULT 0
                        );
                    """)
                    cur.execute("""
                        CREATE TABLE IF NOT EXISTS watchlists (
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            ticker TEXT NOT NULL,
                            added_at TEXT NOT NULL,
                            PRIMARY KEY (user_id, ticker)
                        );
                    """)
                    cur.execute("""
                        CREATE TABLE IF NOT EXISTS reports (
                            id TEXT PRIMARY KEY,
                            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                            ticker TEXT NOT NULL,
                            query TEXT,
                            timestamp TEXT NOT NULL,
                            payload_json TEXT NOT NULL
                        );
                    """)
                conn.commit()
        else:
            with _sqlite_conn() as conn:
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
        logger.error(f"Database initialization failed ({get_storage_backend()}): {exc}")


def _execute_read_one(sql_sqlite: str, sql_pg: str, params: tuple = ()) -> Optional[Dict[str, Any]]:
    if _use_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(sql_pg, params)
                row = cur.fetchone()
                return dict(row) if row else None
    else:
        with _sqlite_conn() as conn:
            row = conn.execute(sql_sqlite, params).fetchone()
            return dict(row) if row else None


def _execute_read_all(sql_sqlite: str, sql_pg: str, params: tuple = ()) -> List[Dict[str, Any]]:
    if _use_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(sql_pg, params)
                return [dict(r) for r in cur.fetchall()]
    else:
        with _sqlite_conn() as conn:
            return [dict(r) for r in conn.execute(sql_sqlite, params).fetchall()]


def _execute_write(sql_sqlite: str, sql_pg: str, params: tuple = ()) -> None:
    if _use_postgres():
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(sql_pg, params)
            conn.commit()
    else:
        with _sqlite_conn() as conn:
            conn.execute(sql_sqlite, params)
            conn.commit()


def count_users() -> int:
    """Return total number of registered users in the active database."""
    init_db()
    try:
        row = _execute_read_one(
            "SELECT COUNT(*) AS cnt FROM users",
            "SELECT COUNT(*) AS cnt FROM users",
        )
        return int(row["cnt"]) if row else 0
    except Exception as exc:
        logger.debug(f"Could not count users: {exc}")
        return 0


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
        if _use_postgres():
            import psycopg2
            try:
                with _pg_conn() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "INSERT INTO users (full_name, email, password_hash, password_salt, theme, created_at) "
                            "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
                            (name, em, pw_hash, salt_hex, "Dark", now),
                        )
                        user_id = cur.fetchone()["id"]
                        for sym in ("INFY.NS", "TCS.NS", "AAPL", "NVDA"):
                            cur.execute(
                                "INSERT INTO watchlists (user_id, ticker, added_at) VALUES (%s, %s, %s) "
                                "ON CONFLICT (user_id, ticker) DO NOTHING",
                                (user_id, sym, now),
                            )
                    conn.commit()
            except psycopg2.IntegrityError:
                return False, "An account with this email address already exists.", None
        else:
            try:
                with _sqlite_conn() as conn:
                    cur = conn.execute(
                        "INSERT INTO users (full_name, email, password_hash, password_salt, theme, created_at) "
                        "VALUES (?, ?, ?, ?, ?, ?)",
                        (name, em, pw_hash, salt_hex, "Dark", now),
                    )
                    user_id = cur.lastrowid
                    for sym in ("INFY.NS", "TCS.NS", "AAPL", "NVDA"):
                        conn.execute(
                            "INSERT OR IGNORE INTO watchlists (user_id, ticker, added_at) VALUES (?, ?, ?)",
                            (user_id, sym, now),
                        )
                    conn.commit()
            except sqlite3.IntegrityError:
                return False, "An account with this email address already exists.", None

        return True, "Account created successfully.", {
            "id": user_id,
            "full_name": name,
            "email": em,
            "theme": "Dark",
            "created_at": now,
        }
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
        row = _execute_read_one(
            "SELECT id, full_name, email, password_hash, password_salt, theme, created_at FROM users WHERE email = ?",
            "SELECT id, full_name, email, password_hash, password_salt, theme, created_at FROM users WHERE LOWER(email) = %s",
            (em,),
        )
        if not row or not _verify_password(password, row["password_hash"], row["password_salt"]):
            return False, "Invalid email or password.", None, None

        token = secrets.token_urlsafe(32)
        ttl_days = 14 if remember_me else 1
        expires = (datetime.now(timezone.utc) + timedelta(days=ttl_days)).isoformat()
        _execute_write(
            "INSERT INTO sessions (token, user_id, expires_at, remember_me) VALUES (?, ?, ?, ?)",
            "INSERT INTO sessions (token, user_id, expires_at, remember_me) VALUES (%s, %s, %s, %s)",
            (token, row["id"], expires, 1 if remember_me else 0),
        )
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
        row = _execute_read_one(
            """
            SELECT u.id, u.full_name, u.email, u.theme, u.created_at, s.expires_at
            FROM sessions s JOIN users u ON u.id = s.user_id
            WHERE s.token = ?
            """,
            """
            SELECT u.id, u.full_name, u.email, u.theme, u.created_at, s.expires_at
            FROM sessions s JOIN users u ON u.id = s.user_id
            WHERE s.token = %s
            """,
            (token,),
        )
        if not row:
            return None
        exp = datetime.fromisoformat(row["expires_at"])
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) >= exp:
            logout_session(token)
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
        _execute_write(
            "DELETE FROM sessions WHERE token = ?",
            "DELETE FROM sessions WHERE token = %s",
            (token,),
        )
    except Exception as exc:
        logger.debug(f"Logout error: {exc}")


def update_user_theme(user_id: int, theme: str) -> None:
    try:
        _execute_write(
            "UPDATE users SET theme = ? WHERE id = ?",
            "UPDATE users SET theme = %s WHERE id = %s",
            ("Light" if theme == "Light" else "Dark", user_id),
        )
    except Exception as exc:
        logger.debug(f"Theme update failed: {exc}")


def update_user_profile(user_id: int, full_name: str) -> Tuple[bool, str]:
    name = (full_name or "").strip()
    if len(name) < 2:
        return False, "Name must be at least 2 characters."
    try:
        _execute_write(
            "UPDATE users SET full_name = ? WHERE id = ?",
            "UPDATE users SET full_name = %s WHERE id = %s",
            (name, user_id),
        )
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
        row = _execute_read_one(
            "SELECT password_hash, password_salt FROM users WHERE id = ?",
            "SELECT password_hash, password_salt FROM users WHERE id = %s",
            (user_id,),
        )
        if not row or not _verify_password(current_password, row["password_hash"], row["password_salt"]):
            return False, "Current password is incorrect."
        new_hash, new_salt = _hash_password(new_password)
        _execute_write(
            "UPDATE users SET password_hash = ?, password_salt = ? WHERE id = ?",
            "UPDATE users SET password_hash = %s, password_salt = %s WHERE id = %s",
            (new_hash, new_salt, user_id),
        )
        return True, "Password updated successfully."
    except Exception as exc:
        logger.error(f"Password change error: {exc}")
        return False, "Could not update password."


# ── Per-User Watchlist & Private Research Reports ──────────────────────────────
def get_user_watchlist(user_id: int) -> List[str]:
    init_db()
    try:
        rows = _execute_read_all(
            "SELECT ticker FROM watchlists WHERE user_id = ? ORDER BY added_at ASC",
            "SELECT ticker FROM watchlists WHERE user_id = %s ORDER BY added_at ASC",
            (user_id,),
        )
        return [r["ticker"] for r in rows]
    except Exception:
        return []


def add_user_watchlist(user_id: int, ticker: str) -> None:
    sym = (ticker or "").strip().upper()
    if not sym:
        return
    try:
        _execute_write(
            "INSERT OR IGNORE INTO watchlists (user_id, ticker, added_at) VALUES (?, ?, ?)",
            "INSERT INTO watchlists (user_id, ticker, added_at) VALUES (%s, %s, %s) ON CONFLICT (user_id, ticker) DO NOTHING",
            (user_id, sym, datetime.now(timezone.utc).isoformat()),
        )
    except Exception as exc:
        logger.debug(f"Watchlist add failed: {exc}")


def remove_user_watchlist(user_id: int, ticker: str) -> None:
    try:
        _execute_write(
            "DELETE FROM watchlists WHERE user_id = ? AND ticker = ?",
            "DELETE FROM watchlists WHERE user_id = %s AND ticker = %s",
            (user_id, ticker.strip().upper()),
        )
    except Exception as exc:
        logger.debug(f"Watchlist remove failed: {exc}")


def save_user_report(user_id: int, record: Dict[str, Any]) -> None:
    init_db()
    try:
        compact = json.loads(json.dumps(record, default=str))
        raw_fin = ((compact.get("state") or {}).get("financial_data") or {}).get("raw_data")
        if isinstance(raw_fin, dict) and "price_history" in raw_fin:
            raw_fin["price_history"] = raw_fin["price_history"][-90:]
        payload = json.dumps(compact, default=str)
        _execute_write(
            "INSERT OR REPLACE INTO reports (id, user_id, ticker, query, timestamp, payload_json) VALUES (?, ?, ?, ?, ?, ?)",
            """
            INSERT INTO reports (id, user_id, ticker, query, timestamp, payload_json)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (id) DO UPDATE SET
                ticker = EXCLUDED.ticker,
                query = EXCLUDED.query,
                timestamp = EXCLUDED.timestamp,
                payload_json = EXCLUDED.payload_json
            """,
            (
                compact["id"],
                user_id,
                compact.get("ticker", ""),
                compact.get("query", ""),
                compact.get("timestamp", ""),
                payload,
            ),
        )
    except Exception as exc:
        logger.debug(f"Report save failed: {exc}")


def get_user_reports(user_id: int, limit: int = 25) -> List[Dict[str, Any]]:
    init_db()
    try:
        rows = _execute_read_all(
            "SELECT payload_json FROM reports WHERE user_id = ? ORDER BY rowid DESC LIMIT ?",
            "SELECT payload_json FROM reports WHERE user_id = %s ORDER BY timestamp DESC LIMIT %s",
            (user_id, limit),
        )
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
        _execute_write(
            "DELETE FROM reports WHERE user_id = ? AND id = ?",
            "DELETE FROM reports WHERE user_id = %s AND id = %s",
            (user_id, report_id),
        )
    except Exception as exc:
        logger.debug(f"Report delete failed: {exc}")
