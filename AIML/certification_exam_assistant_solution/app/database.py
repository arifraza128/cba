"""Small SQLite persistence layer for demo bookings and chat memory."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = BASE_DIR / "data" / "assistant.db"
DB_PATH = Path(os.getenv("DATABASE_PATH", str(DEFAULT_DB_PATH)))


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS bookings (
                booking_id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                exam_code TEXT NOT NULL,
                exam_date TEXT NOT NULL,
                exam_time TEXT NOT NULL,
                exam_mode TEXT NOT NULL,
                voucher_code TEXT,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS conversations (
                session_id TEXT PRIMARY KEY,
                history_json TEXT NOT NULL,
                context_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )


def get_booking(booking_id: str) -> dict[str, Any] | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM bookings WHERE booking_id = ?", (booking_id,)
        ).fetchone()
    return dict(row) if row else None


def create_booking(booking: dict[str, Any]) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO bookings (
                booking_id, student_id, exam_code, exam_date, exam_time,
                exam_mode, voucher_code, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                booking["booking_id"],
                booking["student_id"],
                booking["exam_code"],
                booking["exam_date"],
                booking["exam_time"],
                booking["exam_mode"],
                booking.get("voucher_code"),
                booking["status"],
                booking["created_at"],
            ),
        )


def update_booking_status(booking_id: str, status: str, **updates: str) -> bool:
    allowed = {"exam_date", "exam_time", "exam_mode"}
    fields = {key: value for key, value in updates.items() if key in allowed and value is not None}
    fields["status"] = status
    assignments = ", ".join(f"{column} = ?" for column in fields)
    values = list(fields.values()) + [booking_id]
    with get_connection() as connection:
        cursor = connection.execute(
            f"UPDATE bookings SET {assignments} WHERE booking_id = ?", values
        )
        return cursor.rowcount > 0


def load_conversation(session_id: str) -> tuple[list[dict[str, str]], dict[str, Any]]:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT history_json, context_json FROM conversations WHERE session_id = ?",
            (session_id,),
        ).fetchone()
    if not row:
        return [], {}
    try:
        history = json.loads(row["history_json"])
        context = json.loads(row["context_json"])
        return history, context
    except (json.JSONDecodeError, TypeError):
        return [], {}


def save_conversation(
    session_id: str,
    history: list[dict[str, str]],
    context: dict[str, Any],
) -> None:
    timestamp = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO conversations (session_id, history_json, context_json, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                history_json = excluded.history_json,
                context_json = excluded.context_json,
                updated_at = excluded.updated_at
            """,
            (session_id, json.dumps(history[-30:]), json.dumps(context), timestamp),
        )


init_db()
