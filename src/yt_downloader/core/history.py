"""SQLite-backed download history storage."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from yt_downloader.core.models import HistoryRecord
from yt_downloader.core.settings import get_app_data_dir

_SCHEMA = """
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT NOT NULL,
    title TEXT NOT NULL,
    mode TEXT NOT NULL,
    format_label TEXT NOT NULL,
    output_path TEXT NOT NULL,
    file_size INTEGER NOT NULL DEFAULT 0,
    uploader TEXT NOT NULL DEFAULT '',
    thumbnail_url TEXT NOT NULL DEFAULT '',
    completed_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_history_completed_at ON history(completed_at DESC);
"""


class HistoryStore:
    """Stores completed download records in SQLite."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else (get_app_data_dir() / "history.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(_SCHEMA)
            cols = {row["name"] for row in conn.execute("PRAGMA table_info(history)").fetchall()}
            if "uploader" not in cols:
                conn.execute("ALTER TABLE history ADD COLUMN uploader TEXT NOT NULL DEFAULT ''")
            if "thumbnail_url" not in cols:
                conn.execute("ALTER TABLE history ADD COLUMN thumbnail_url TEXT NOT NULL DEFAULT ''")

    def add(self, record: HistoryRecord) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO history (url, title, mode, format_label, output_path, file_size, uploader, thumbnail_url, completed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.url,
                    record.title,
                    record.mode,
                    record.format_label,
                    record.output_path,
                    int(record.file_size),
                    record.uploader or "",
                    record.thumbnail_url or "",
                    record.completed_at,
                ),
            )
            return int(cur.lastrowid or 0)

    def list_all(
        self,
        query: str = "",
        mode: str | None = None,
        limit: int = 200,
    ) -> list[HistoryRecord]:
        q = query.strip()
        clauses: list[str] = []
        params: list[object] = []

        if mode in {"video", "audio"}:
            clauses.append("mode = ?")
            params.append(mode)

        if q:
            like = f"%{q}%"
            clauses.append("(title LIKE ? OR url LIKE ? OR format_label LIKE ? OR uploader LIKE ?)")
            params.extend([like, like, like, like])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(int(limit))

        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT id, url, title, mode, format_label, output_path, file_size, uploader, thumbnail_url, completed_at
                FROM history
                {where_sql}
                ORDER BY id DESC
                LIMIT ?
                """,
                tuple(params),
            ).fetchall()

        return [
            HistoryRecord(
                id=row["id"],
                url=row["url"],
                title=row["title"],
                mode=row["mode"],
                format_label=row["format_label"],
                output_path=row["output_path"],
                file_size=row["file_size"],
                uploader=row["uploader"] or "",
                thumbnail_url=row["thumbnail_url"] or "",
                completed_at=row["completed_at"],
            )
            for row in rows
        ]

    def delete(self, record_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM history WHERE id = ?", (int(record_id),))

    def clear(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM history")
