"""SQLite persistence and immutable assurance-case version snapshots."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .schema import AssuranceCase


DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "a2pec_studio.db"


class CaseRepository:
    def __init__(self, path: Path | str = DEFAULT_DB) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with closing(self._connect()) as connection:
            with connection:
                connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS cases (
                    case_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    latest_version INTEGER NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS case_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    author TEXT NOT NULL,
                    note TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    UNIQUE(case_id, version)
                );
                """
                )

    def save_version(self, case: AssuranceCase, author: str, note: str) -> int:
        created_at = datetime.now(timezone.utc).isoformat()
        payload = json.dumps(case.to_dict(), ensure_ascii=False)
        with closing(self._connect()) as connection:
            with connection:
                row = connection.execute(
                    "SELECT COALESCE(MAX(version), 0) AS version FROM case_versions WHERE case_id = ?",
                    (case.case_id,),
                ).fetchone()
                version = int(row["version"]) + 1
                connection.execute(
                    """
                    INSERT INTO case_versions(case_id, version, created_at, author, note, payload)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (case.case_id, version, created_at, author.strip() or "Assurance author", note.strip(), payload),
                )
                connection.execute(
                    """
                    INSERT INTO cases(case_id, title, latest_version, updated_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(case_id) DO UPDATE SET
                        title = excluded.title,
                        latest_version = excluded.latest_version,
                        updated_at = excluded.updated_at
                    """,
                    (case.case_id, case.title, version, created_at),
                )
        return version

    def list_cases(self) -> list[dict[str, Any]]:
        with closing(self._connect()) as connection:
            rows = connection.execute(
                "SELECT case_id, title, latest_version, updated_at FROM cases ORDER BY updated_at DESC"
            ).fetchall()
        return [dict(row) for row in rows]

    def list_versions(self, case_id: str) -> list[dict[str, Any]]:
        with closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT id, case_id, version, created_at, author, note
                FROM case_versions WHERE case_id = ? ORDER BY version DESC
                """,
                (case_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def load_version(self, case_id: str, version: int | None = None) -> AssuranceCase | None:
        query = "SELECT payload FROM case_versions WHERE case_id = ?"
        params: tuple[Any, ...] = (case_id,)
        if version is None:
            query += " ORDER BY version DESC LIMIT 1"
        else:
            query += " AND version = ? LIMIT 1"
            params = (case_id, version)
        with closing(self._connect()) as connection:
            row = connection.execute(query, params).fetchone()
        return AssuranceCase.from_dict(json.loads(row["payload"])) if row else None
