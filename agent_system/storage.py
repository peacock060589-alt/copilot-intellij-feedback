import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


class Storage:
    def __init__(self, path: str = "agent_system.db") -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self.connection() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS processes (
                    id TEXT PRIMARY KEY,
                    data TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    process_id TEXT,
                    actor TEXT NOT NULL,
                    action TEXT NOT NULL,
                    details TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_audit_process
                ON audit_events(process_id);
                """
            )

    def save_process(self, process: dict) -> None:
        with self.connection() as connection:
            connection.execute(
                "INSERT INTO processes(id, data) VALUES (?, ?) "
                "ON CONFLICT(id) DO UPDATE SET data = excluded.data",
                (process["id"], json.dumps(process, ensure_ascii=False)),
            )

    def get_process(self, process_id: str) -> dict | None:
        with self.connection() as connection:
            row = connection.execute(
                "SELECT data FROM processes WHERE id = ?", (process_id,)
            ).fetchone()
        return json.loads(row["data"]) if row else None

    def list_processes(self) -> list[dict]:
        with self.connection() as connection:
            rows = connection.execute(
                "SELECT data FROM processes ORDER BY rowid DESC"
            ).fetchall()
        return [json.loads(row["data"]) for row in rows]

    def add_audit_event(
        self,
        process_id: str | None,
        actor: str,
        action: str,
        details: dict,
        created_at: str,
    ) -> None:
        with self.connection() as connection:
            connection.execute(
                "INSERT INTO audit_events"
                "(process_id, actor, action, details, created_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (
                    process_id,
                    actor,
                    action,
                    json.dumps(details, ensure_ascii=False),
                    created_at,
                ),
            )

    def list_audit_events(self, process_id: str | None = None) -> list[dict]:
        query = "SELECT * FROM audit_events"
        params: tuple = ()
        if process_id:
            query += " WHERE process_id = ?"
            params = (process_id,)
        query += " ORDER BY id DESC"
        with self.connection() as connection:
            rows = connection.execute(query, params).fetchall()
        return [
            {
                "id": row["id"],
                "process_id": row["process_id"],
                "actor": row["actor"],
                "action": row["action"],
                "details": json.loads(row["details"]),
                "created_at": row["created_at"],
            }
            for row in rows
        ]
