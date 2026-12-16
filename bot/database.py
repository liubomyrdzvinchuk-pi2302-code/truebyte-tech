"""База даних із заявками. SQLite вбудований у Python, встановлювати нічого не треба."""
import json
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

FOLDER = Path(__file__).resolve().parent / "data"
DB_FILE = FOLDER / "requests.db"
JSON_FILE = FOLDER / "requests.json"

STATUSES = ["new", "work", "done", "spam"]


def query(sql, params=()):
    """Виконує SQL-запит і повертає рядки як список словників."""
    with closing(sqlite3.connect(DB_FILE, timeout=10)) as connection:
        connection.row_factory = sqlite3.Row
        with connection:
            return [dict(row) for row in connection.execute(sql, params).fetchall()]


def create_table():
    FOLDER.mkdir(exist_ok=True)
    query("""
        CREATE TABLE IF NOT EXISTS requests (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            code    TEXT UNIQUE NOT NULL,
            created TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            source  TEXT NOT NULL,
            name    TEXT NOT NULL,
            contact TEXT NOT NULL,
            subject TEXT NOT NULL,
            message TEXT NOT NULL,
            status  TEXT NOT NULL DEFAULT 'new'
        )
    """)
    save_json()


def add_request(source, name, contact, subject, message):
    code = secrets.token_hex(6).upper()
    query(
        "INSERT INTO requests (code, source, name, contact, subject, message) VALUES (?, ?, ?, ?, ?, ?)",
        (code, source, name[:100], contact[:150], subject[:200], message[:3000]),
    )
    save_json()
    return find_request(code)


def find_request(code):
    rows = query("SELECT * FROM requests WHERE code = ?", (code.strip().upper(),))
    return rows[0] if rows else None


def all_requests():
    return query("SELECT * FROM requests ORDER BY id DESC")


def set_status(code, status):
    if status not in STATUSES:
        raise ValueError("unknown status")
    query("UPDATE requests SET status = ? WHERE code = ?", (status, code))
    save_json()


def save_json():
    """Тримає поруч копію всіх заявок у форматі JSON."""
    text = json.dumps(all_requests(), ensure_ascii=False, indent=2)
    JSON_FILE.write_text(text, encoding="utf-8")
