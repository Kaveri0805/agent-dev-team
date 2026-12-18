"""SQLite storage for runs and evaluation results."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from agent_team.models import RunRecord

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    eval_id TEXT,
    task_id TEXT,
    mode TEXT NOT NULL,
    model TEXT NOT NULL,
    status TEXT NOT NULL,
    solved INTEGER,               -- hidden tests passed (evals only)
    failure TEXT,
    cost_usd REAL NOT NULL,
    tokens INTEGER NOT NULL,
    seconds REAL NOT NULL,
    test_loops INTEGER NOT NULL,
    review_loops INTEGER NOT NULL,
    record_json TEXT NOT NULL
);
"""


@dataclass(frozen=True)
class ModeSummary:
    mode: str
    model: str
    runs: int
    solve_rate: float
    avg_cost_usd: float
    avg_seconds: float
    avg_loops: float


class Store:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def save(
        self,
        record: RunRecord,
        *,
        eval_id: str | None = None,
        task_id: str | None = None,
        solved: bool | None = None,
    ) -> int:
        with self._conn() as conn:
            cur = conn.execute(
                """INSERT INTO runs (eval_id, task_id, mode, model, status, solved, failure,
                   cost_usd, tokens, seconds, test_loops, review_loops, record_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    eval_id,
                    task_id,
                    record.mode.value,
                    record.model,
                    record.status.value,
                    None if solved is None else int(solved),
                    record.failure.value if record.failure else None,
                    record.usage.cost_usd,
                    record.usage.total_tokens,
                    record.seconds,
                    record.test_loops,
                    record.review_loops,
                    record.model_dump_json(),
                ),
            )
            return int(cur.lastrowid or 0)

    def latest_eval_id(self) -> str | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT eval_id FROM runs WHERE eval_id IS NOT NULL ORDER BY id DESC LIMIT 1"
            ).fetchone()
        return row[0] if row else None

    def summarize(self, eval_id: str) -> list[ModeSummary]:
        with self._conn() as conn:
            rows = conn.execute(
                """SELECT mode, model, COUNT(*), AVG(solved), AVG(cost_usd), AVG(seconds),
                          AVG(test_loops + review_loops)
                   FROM runs WHERE eval_id = ? GROUP BY mode, model ORDER BY AVG(solved) DESC""",
                (eval_id,),
            ).fetchall()
        return [
            ModeSummary(r[0], r[1], r[2], r[3] or 0.0, r[4] or 0.0, r[5] or 0.0, r[6] or 0.0)
            for r in rows
        ]

    def failures(self, eval_id: str) -> list[tuple[str, str, int]]:
        with self._conn() as conn:
            rows = conn.execute(
                """SELECT mode, COALESCE(failure, 'hidden_tests_failed'), COUNT(*) FROM runs
                   WHERE eval_id = ? AND solved = 0 GROUP BY mode, 2 ORDER BY mode, 3 DESC""",
                (eval_id,),
            ).fetchall()
        return [(r[0], r[1], r[2]) for r in rows]
