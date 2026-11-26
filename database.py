"""Database layer for LifePath.

Uses a single SQLite file (`lifepath.db`) to store users and their saving plans.
All functions are intentionally small and return plain dicts so the Flask layer
stays thin and easy to test.
"""

import os
import sqlite3
from datetime import datetime, timezone

# Place the DB next to the application code.
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lifepath.db")


def get_connection() -> sqlite3.Connection:
    """Return a connection with row factory enabled for dict-style access."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    # Enforce foreign key constraints.
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Create tables if they do not exist yet. Safe to call on every startup."""
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                plan_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );
            """
        )


def create_user(username: str, password_hash: str) -> int | None:
    """
    Insert a new user.

    Returns the new user id, or None if the username already exists.
    """
    try:
        with get_connection() as conn:
            cursor = conn.execute(
                "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
                (username, password_hash, datetime.now(timezone.utc).isoformat()),
            )
            return cursor.lastrowid
    except sqlite3.IntegrityError:
        # UNIQUE constraint on username.
        return None


def get_user_by_username(username: str) -> dict | None:
    """Fetch a user by username, or return None if not found."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, username, password_hash FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        return dict(row) if row else None


def save_plan(user_id: int, title: str, plan_json: str) -> int:
    """Persist a plan for a user and return its id."""
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO plans (user_id, title, plan_json, created_at) VALUES (?, ?, ?, ?)",
            (
                user_id,
                title,
                plan_json,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        return cursor.lastrowid


def get_plans(user_id: int) -> list[dict]:
    """Return all plans belonging to a user, newest first."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, user_id, title, plan_json, created_at FROM plans WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
        return [dict(row) for row in rows]


def get_plan_by_id(plan_id: int) -> dict | None:
    """Fetch a single plan by id (caller must check user_id ownership)."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, user_id, title, plan_json, created_at FROM plans WHERE id = ?",
            (plan_id,),
        ).fetchone()
        return dict(row) if row else None


def delete_plan(plan_id: int) -> bool:
    """Delete a plan by id. Returns True if a row was removed."""
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM plans WHERE id = ?", (plan_id,))
        return cursor.rowcount > 0
