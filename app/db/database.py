from __future__ import annotations

import hashlib
import json
import logging
import os
import secrets
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

LOGGER = logging.getLogger(__name__)

DEFAULT_ADMIN_USERNAME = os.getenv("ADMIN_DEFAULT_USERNAME", "admin")
DEFAULT_ADMIN_PASSWORD = os.getenv("ADMIN_DEFAULT_PASSWORD", "admin123")


def get_db_path() -> Path:
    # Root path of the repo
    root = Path(__file__).resolve().parents[2]
    db_dir = root / "db"
    db_dir.mkdir(parents=True, exist_ok=True)
    return db_dir / "app.db"


def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def hash_password(password: str, salt_hex: Optional[str] = None) -> Tuple[str, str]:
    """Hashes a password using PBKDF2-HMAC-SHA256 with 600,000 rounds."""
    if salt_hex is None:
        salt = secrets.token_bytes(16)
        salt_hex = salt.hex()
    else:
        salt = bytes.fromhex(salt_hex)

    pw_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        600_000,
    ).hex()
    return pw_hash, salt_hex


def verify_password(password: str, password_hash: str, salt_hex: str) -> bool:
    try:
        calculated_hash, _ = hash_password(password, salt_hex)
        return secrets.compare_digest(calculated_hash, password_hash)
    except Exception:
        return False


def init_db() -> None:
    """Initializes SQLite schema and seeds default admin if needed."""
    with get_db_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                email TEXT DEFAULT '',
                password_hash TEXT NOT NULL,
                password_salt TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('admin', 'user')),
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                is_active INTEGER DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS auth_tokens (
                token TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                expires_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS chat_sessions (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                title TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS chat_messages (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                sources_json TEXT DEFAULT '[]',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS document_audit_log (
                id TEXT PRIMARY KEY,
                source_path TEXT NOT NULL,
                action TEXT NOT NULL,
                admin_id TEXT NOT NULL,
                chunk_count INTEGER NOT NULL,
                content_hash TEXT NOT NULL,
                details TEXT DEFAULT '',
                timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(admin_id) REFERENCES users(id)
            );
            """
        )
        conn.commit()

    seed_default_admin()


def seed_default_admin() -> None:
    """Ensures at least one admin account exists."""
    with get_db_connection() as conn:
        cursor = conn.execute("SELECT id FROM users WHERE role = 'admin' LIMIT 1;")
        if cursor.fetchone() is None:
            admin_id = str(uuid.uuid4())
            pw_hash, salt_hex = hash_password(DEFAULT_ADMIN_PASSWORD)
            conn.execute(
                """
                INSERT INTO users (id, username, email, password_hash, password_salt, role, is_active)
                VALUES (?, ?, ?, ?, ?, 'admin', 1);
                """,
                (admin_id, DEFAULT_ADMIN_USERNAME, "admin@dau.ac.in", pw_hash, salt_hex),
            )
            conn.commit()
            LOGGER.info(
                "Created default admin account: '%s' (password: '%s')",
                DEFAULT_ADMIN_USERNAME,
                DEFAULT_ADMIN_PASSWORD,
            )


# ---------------- USER MANAGEMENT ----------------

def create_user(username: str, password: str, role: str = "user", email: str = "") -> Dict[str, Any]:
    username = username.strip()
    if not username:
        raise ValueError("Username cannot be empty")
    if len(password) < 4:
        raise ValueError("Password must be at least 4 characters long")
    if role not in ("admin", "user"):
        raise ValueError("Role must be 'admin' or 'user'")

    user_id = str(uuid.uuid4())
    pw_hash, salt_hex = hash_password(password)

    with get_db_connection() as conn:
        try:
            conn.execute(
                """
                INSERT INTO users (id, username, email, password_hash, password_salt, role, is_active)
                VALUES (?, ?, ?, ?, ?, ?, 1);
                """,
                (user_id, username, email.strip(), pw_hash, salt_hex, role),
            )
            conn.commit()
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Username '{username}' already exists") from exc

    return {
        "id": user_id,
        "username": username,
        "email": email.strip(),
        "role": role,
        "is_active": True,
    }


def authenticate_user(username: str, password: str) -> Optional[Dict[str, Any]]:
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE username = ? AND is_active = 1;",
            (username.strip(),),
        ).fetchone()

        if not row:
            return None

        if verify_password(password, row["password_hash"], row["password_salt"]):
            return {
                "id": row["id"],
                "username": row["username"],
                "email": row["email"],
                "role": row["role"],
                "created_at": row["created_at"],
            }
        return None


def create_auth_token(user_id: str, days_valid: int = 14) -> str:
    token = secrets.token_urlsafe(32)
    expires_at = (datetime.now(timezone.utc) + timedelta(days=days_valid)).isoformat()

    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO auth_tokens (token, user_id, expires_at)
            VALUES (?, ?, ?);
            """,
            (token, user_id, expires_at),
        )
        conn.commit()
    return token


def get_user_by_token(token: str) -> Optional[Dict[str, Any]]:
    if not token:
        return None

    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        row = conn.execute(
            """
            SELECT u.id, u.username, u.email, u.role, u.is_active, u.created_at, t.expires_at
            FROM auth_tokens t
            JOIN users u ON t.user_id = u.id
            WHERE t.token = ? AND u.is_active = 1;
            """,
            (token,),
        ).fetchone()

        if not row:
            return None

        # Check expiration
        if row["expires_at"] < now_iso:
            conn.execute("DELETE FROM auth_tokens WHERE token = ?;", (token,))
            conn.commit()
            return None

        return {
            "id": row["id"],
            "username": row["username"],
            "email": row["email"],
            "role": row["role"],
            "created_at": row["created_at"],
        }


def delete_auth_token(token: str) -> bool:
    with get_db_connection() as conn:
        cursor = conn.execute("DELETE FROM auth_tokens WHERE token = ?;", (token,))
        conn.commit()
        return cursor.rowcount > 0


def list_users() -> List[Dict[str, Any]]:
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, username, email, role, is_active, created_at
            FROM users
            ORDER BY created_at DESC;
            """
        ).fetchall()
        return [dict(r) for r in rows]


def delete_user(user_id: str) -> bool:
    with get_db_connection() as conn:
        # Prevent deleting the last admin
        admin_count = conn.execute("SELECT COUNT(*) as cnt FROM users WHERE role = 'admin';").fetchone()["cnt"]
        target = conn.execute("SELECT role FROM users WHERE id = ?;", (user_id,)).fetchone()
        if not target:
            return False
        if target["role"] == "admin" and admin_count <= 1:
            raise ValueError("Cannot delete the last admin account")

        cursor = conn.execute("DELETE FROM users WHERE id = ?;", (user_id,))
        conn.commit()
        return cursor.rowcount > 0


# ---------------- CHAT SESSIONS & MESSAGES (PER-USER) ----------------

def get_or_create_session(session_id: str, user_id: str, title: str = "") -> Dict[str, Any]:
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM chat_sessions WHERE id = ? AND user_id = ?;",
            (session_id, user_id),
        ).fetchone()
        if row:
            return dict(row)

        now_iso = datetime.now(timezone.utc).isoformat()
        final_title = title.strip() or f"Chat {session_id[:8]}"
        conn.execute(
            """
            INSERT INTO chat_sessions (id, user_id, title, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?);
            """,
            (session_id, user_id, final_title, now_iso, now_iso),
        )
        conn.commit()
        return {
            "id": session_id,
            "user_id": user_id,
            "title": final_title,
            "created_at": now_iso,
            "updated_at": now_iso,
        }


def list_user_sessions(user_id: str) -> List[Dict[str, Any]]:
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, user_id, title, created_at, updated_at
            FROM chat_sessions
            WHERE user_id = ?
            ORDER BY updated_at DESC;
            """,
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def get_session_history(session_id: str, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
    with get_db_connection() as conn:
        if user_id:
            # Check ownership
            session = conn.execute(
                "SELECT id FROM chat_sessions WHERE id = ? AND user_id = ?;",
                (session_id, user_id),
            ).fetchone()
            if not session:
                return []

        rows = conn.execute(
            """
            SELECT id, session_id, role, content, sources_json, created_at
            FROM chat_messages
            WHERE session_id = ?
            ORDER BY created_at ASC;
            """,
            (session_id,),
        ).fetchall()

        messages = []
        for r in rows:
            sources = []
            if r["sources_json"]:
                try:
                    sources = json.loads(r["sources_json"])
                except Exception:
                    sources = []
            messages.append({
                "id": r["id"],
                "role": r["role"],
                "content": r["content"],
                "sources": sources,
                "created_at": r["created_at"],
            })
        return messages


def add_chat_turn(
    session_id: str,
    user_id: str,
    user_message: str,
    assistant_message: str,
    sources: Optional[List[Dict[str, Any]]] = None,
) -> None:
    now_iso = datetime.now(timezone.utc).isoformat()
    sources_json = json.dumps(sources or [], ensure_ascii=False)

    with get_db_connection() as conn:
        # Check session exists, create if not
        session = conn.execute(
            "SELECT id, title FROM chat_sessions WHERE id = ? AND user_id = ?;",
            (session_id, user_id),
        ).fetchone()

        if not session:
            title = user_message[:36] + "..." if len(user_message) > 36 else user_message
            conn.execute(
                """
                INSERT INTO chat_sessions (id, user_id, title, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?);
                """,
                (session_id, user_id, title, now_iso, now_iso),
            )
        else:
            # Update timestamp and title if it was default
            conn.execute(
                "UPDATE chat_sessions SET updated_at = ? WHERE id = ?;",
                (now_iso, session_id),
            )

        # Insert user message
        conn.execute(
            """
            INSERT INTO chat_messages (id, session_id, role, content, sources_json, created_at)
            VALUES (?, ?, 'user', ?, '[]', ?);
            """,
            (str(uuid.uuid4()), session_id, user_message, now_iso),
        )

        # Insert assistant message
        conn.execute(
            """
            INSERT INTO chat_messages (id, session_id, role, content, sources_json, created_at)
            VALUES (?, ?, 'assistant', ?, ?, ?);
            """,
            (str(uuid.uuid4()), session_id, assistant_message, sources_json, now_iso),
        )
        conn.commit()


def delete_user_session(session_id: str, user_id: str) -> bool:
    with get_db_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM chat_sessions WHERE id = ? AND user_id = ?;",
            (session_id, user_id),
        )
        conn.commit()
        return cursor.rowcount > 0


# ---------------- AUDIT LOG ----------------

def log_document_action(
    source_path: str,
    action: str,
    admin_id: str,
    chunk_count: int,
    content_hash: str,
    details: str = "",
) -> None:
    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO document_audit_log (id, source_path, action, admin_id, chunk_count, content_hash, details)
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (
                str(uuid.uuid4()),
                source_path,
                action,
                admin_id,
                chunk_count,
                content_hash,
                details,
            ),
        )
        conn.commit()


def get_document_audit_logs(limit: int = 50) -> List[Dict[str, Any]]:
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT l.id, l.source_path, l.action, l.admin_id, u.username as admin_username,
                   l.chunk_count, l.content_hash, l.details, l.timestamp
            FROM document_audit_log l
            LEFT JOIN users u ON l.admin_id = u.id
            ORDER BY l.timestamp DESC
            LIMIT ?;
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]
