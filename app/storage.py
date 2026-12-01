"""Saves every audit in SQLite so past reports can be listed and compared.

The full report is stored as JSON; the columns we filter or sort on (url, score, time)
are stored separately so we never have to parse JSON to list audits.
"""
import json
import sqlite3
from contextlib import closing

from app import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS audits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT NOT NULL,
    audited_at TEXT NOT NULL,
    overall_score REAL NOT NULL,
    pages_crawled INTEGER NOT NULL,
    report_json TEXT NOT NULL
)
"""


def connect(db_path: str | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path or config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute(SCHEMA)
    return conn


def save_audit(report: dict, db_path: str | None = None) -> int:
    with closing(connect(db_path)) as conn, conn:   # second "conn" commits the transaction
        cursor = conn.execute(
            "INSERT INTO audits (url, audited_at, overall_score, pages_crawled, report_json) "
            "VALUES (?, ?, ?, ?, ?)",   # placeholders, never string formatting, so no SQL injection
            (report["url"], report["audited_at"], report["overall_score"],
             report["pages_crawled"], json.dumps(report)),
        )
        return cursor.lastrowid


def list_audits(limit: int = 20, db_path: str | None = None) -> list[dict]:
    with closing(connect(db_path)) as conn:
        rows = conn.execute(
            "SELECT id, url, audited_at, overall_score, pages_crawled "
            "FROM audits ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(row) for row in rows]


def get_audit(audit_id: int, db_path: str | None = None) -> dict | None:
    with closing(connect(db_path)) as conn:
        row = conn.execute("SELECT report_json FROM audits WHERE id = ?", (audit_id,)).fetchone()
    return json.loads(row["report_json"]) if row else None
