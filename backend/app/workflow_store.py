"""结论送审工作流的持久化：跨页选择会话、批量送审回执、项目审阅台账。

业务记录仍保存在 Store 的「每模块一个 JSON 快照」里；工作流状态使用
同一个 SQLite 数据库文件中的独立表，保证：

- 跨页选择按结论内部编号（id）保存，不依赖当前页序；
- 批量送审每处理一条就落一次回执，中断后可按批次/选择恢复核对；
- 每次成功送审同步一条项目审阅台账记录，回执与台账可互相追溯。
"""
from __future__ import annotations

from contextlib import closing
import json
import secrets
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from app.store import store


def now_text() -> str:
    return datetime.now().isoformat(timespec="seconds")


def new_business_id(prefix: str) -> str:
    return f"{prefix}-{datetime.now().strftime('%Y%m%d%H%M%S')}-{secrets.token_hex(3).upper()}"


SELECTION_COLUMNS = (
    "selection_id", "project", "query_json", "ids_json",
    "state", "batch_id", "created_at", "updated_at",
)
BATCH_COLUMNS = (
    "batch_id", "selection_id", "project", "query_json", "ids_json",
    "action", "status", "items_json", "counts_json",
    "created_at", "updated_at",
)
LEDGER_COLUMNS = (
    "ledger_id", "batch_id", "project", "conclusion_id", "report_no",
    "short_name", "action", "from_status", "to_status", "message", "created_at",
)


class WorkflowStore:
    """结论工作流三张表的薄封装；每次操作使用独立连接，兼容线程池请求。"""

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else store.path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS conclusion_selections (
                    selection_id TEXT PRIMARY KEY,
                    project TEXT NOT NULL DEFAULT '',
                    query_json TEXT NOT NULL DEFAULT '{}',
                    ids_json TEXT NOT NULL DEFAULT '[]',
                    state TEXT NOT NULL DEFAULT 'active',
                    batch_id TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS conclusion_batches (
                    batch_id TEXT PRIMARY KEY,
                    selection_id TEXT,
                    project TEXT NOT NULL DEFAULT '',
                    query_json TEXT NOT NULL DEFAULT '{}',
                    ids_json TEXT NOT NULL DEFAULT '[]',
                    action TEXT NOT NULL DEFAULT '提交确认',
                    status TEXT NOT NULL DEFAULT 'processing',
                    items_json TEXT NOT NULL DEFAULT '[]',
                    counts_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS conclusion_ledger (
                    ledger_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    batch_id TEXT NOT NULL,
                    project TEXT NOT NULL DEFAULT '',
                    conclusion_id INTEGER NOT NULL,
                    report_no TEXT DEFAULT '',
                    short_name TEXT DEFAULT '',
                    action TEXT NOT NULL,
                    from_status TEXT DEFAULT '',
                    to_status TEXT DEFAULT '',
                    message TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_conclusion_ledger_project
                    ON conclusion_ledger(project, ledger_id);
                CREATE INDEX IF NOT EXISTS idx_conclusion_batches_project
                    ON conclusion_batches(project, created_at);
                """
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=10)

    # ---- 选择会话 -------------------------------------------------------

    @staticmethod
    def _selection_from_row(row: tuple[Any, ...] | None) -> dict[str, Any] | None:
        if row is None:
            return None
        return {
            "selection_id": row[0],
            "project": row[1] or "",
            "query": json.loads(row[2] or "{}"),
            "ids": json.loads(row[3] or "[]"),
            "state": row[4] or "active",
            "batch_id": row[5],
            "created_at": row[6],
            "updated_at": row[7],
        }

    def save_selection(
        self,
        *,
        project: str,
        ids: list[int],
        query: dict[str, Any] | None = None,
        selection_id: str | None = None,
        state: str = "active",
        batch_id: str | None = None,
    ) -> dict[str, Any]:
        sid = selection_id or new_business_id("SEL")
        ts = now_text()
        with closing(self._connect()) as db, db:
            db.execute(
                "INSERT INTO conclusion_selections("
                "selection_id, project, query_json, ids_json, state, batch_id, created_at, updated_at"
                ") VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(selection_id) DO UPDATE SET "
                "project=excluded.project, query_json=excluded.query_json, ids_json=excluded.ids_json, "
                "state=excluded.state, batch_id=excluded.batch_id, updated_at=excluded.updated_at",
                (
                    sid, project or "", json.dumps(query or {}, ensure_ascii=False),
                    json.dumps(list(ids), ensure_ascii=False), state, batch_id, ts, ts,
                ),
            )
        result = self.get_selection(sid)
        assert result is not None
        return result

    def get_selection(self, selection_id: str) -> dict[str, Any] | None:
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT selection_id, project, query_json, ids_json, state, batch_id, created_at, updated_at "
                "FROM conclusion_selections WHERE selection_id=?",
                (selection_id,),
            ).fetchone()
        return self._selection_from_row(row)

    def link_selection_batch(self, selection_id: str, batch_id: str) -> None:
        ts = now_text()
        with closing(self._connect()) as db, db:
            db.execute(
                "UPDATE conclusion_selections SET batch_id=?, state='consumed', updated_at=? "
                "WHERE selection_id=?",
                (batch_id, ts, selection_id),
            )

    # ---- 批次回执 -------------------------------------------------------

    @staticmethod
    def _batch_from_row(row: tuple[Any, ...] | None) -> dict[str, Any] | None:
        if row is None:
            return None
        return {
            "batch_id": row[0],
            "selection_id": row[1],
            "project": row[2] or "",
            "query": json.loads(row[3] or "{}"),
            "ids": json.loads(row[4] or "[]"),
            "action": row[5] or "提交确认",
            "status": row[6] or "processing",
            "items": json.loads(row[7] or "[]"),
            "counts": json.loads(row[8] or "{}"),
            "created_at": row[9],
            "updated_at": row[10],
        }

    def create_batch(
        self,
        *,
        project: str,
        ids: list[int],
        query: dict[str, Any] | None,
        action: str,
        selection_id: str | None = None,
        batch_id: str | None = None,
    ) -> dict[str, Any]:
        bid = batch_id or new_business_id("BATCH")
        ts = now_text()
        with closing(self._connect()) as db, db:
            db.execute(
                "INSERT INTO conclusion_batches("
                "batch_id, selection_id, project, query_json, ids_json, action, status, "
                "items_json, counts_json, created_at, updated_at"
                ") VALUES (?, ?, ?, ?, ?, ?, 'processing', '[]', '{}', ?, ?)",
                (
                    bid, selection_id, project or "",
                    json.dumps(query or {}, ensure_ascii=False),
                    json.dumps(list(ids), ensure_ascii=False), action, ts, ts,
                ),
            )
        result = self.get_batch(bid)
        assert result is not None
        return result

    def update_batch(
        self,
        batch_id: str,
        *,
        items: list[dict[str, Any]],
        status: str | None = None,
        counts: dict[str, int] | None = None,
    ) -> dict[str, Any] | None:
        ts = now_text()
        with closing(self._connect()) as db, db:
            db.execute(
                "UPDATE conclusion_batches SET items_json=?, counts_json=?, "
                "status=COALESCE(?, status), updated_at=? WHERE batch_id=?",
                (
                    json.dumps(items, ensure_ascii=False),
                    json.dumps(counts or {}, ensure_ascii=False),
                    status, ts, batch_id,
                ),
            )
        return self.get_batch(batch_id)

    def get_batch(self, batch_id: str) -> dict[str, Any] | None:
        with closing(self._connect()) as db:
            row = db.execute(
                "SELECT batch_id, selection_id, project, query_json, ids_json, action, status, "
                "items_json, counts_json, created_at, updated_at "
                "FROM conclusion_batches WHERE batch_id=?",
                (batch_id,),
            ).fetchone()
        return self._batch_from_row(row)

    def list_batches(self, project: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        sql = (
            "SELECT batch_id, selection_id, project, query_json, ids_json, action, status, "
            "items_json, counts_json, created_at, updated_at FROM conclusion_batches"
        )
        params: list[Any] = []
        if project and str(project).strip():
            sql += " WHERE project=?"
            params.append(str(project).strip())
        sql += " ORDER BY rowid DESC LIMIT ?"
        params.append(max(1, min(limit, 200)))
        with closing(self._connect()) as db:
            rows = db.execute(sql, params).fetchall()
        return [b for row in rows if (b := self._batch_from_row(row)) is not None]

    # ---- 项目审阅台账 ---------------------------------------------------

    def add_ledger_entry(
        self,
        *,
        batch_id: str,
        project: str,
        conclusion_id: int,
        report_no: str,
        short_name: str,
        action: str,
        from_status: str,
        to_status: str,
        message: str,
    ) -> int:
        ts = now_text()
        with closing(self._connect()) as db, db:
            cur = db.execute(
                "INSERT INTO conclusion_ledger("
                "batch_id, project, conclusion_id, report_no, short_name, action, "
                "from_status, to_status, message, created_at"
                ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    batch_id, project or "", int(conclusion_id), report_no or "", short_name or "",
                    action, from_status or "", to_status or "", message or "", ts,
                ),
            )
            return int(cur.lastrowid)

    def list_ledger(
        self,
        project: str | None = None,
        batch_id: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        sql = (
            "SELECT ledger_id, batch_id, project, conclusion_id, report_no, short_name, "
            "action, from_status, to_status, message, created_at FROM conclusion_ledger"
        )
        clauses: list[str] = []
        params: list[Any] = []
        if project and str(project).strip():
            clauses.append("project=?")
            params.append(str(project).strip())
        if batch_id:
            clauses.append("batch_id=?")
            params.append(batch_id)
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY ledger_id DESC LIMIT ?"
        params.append(max(1, min(limit, 500)))
        with closing(self._connect()) as db:
            rows = db.execute(sql, params).fetchall()
        return [
            {
                "ledger_id": row[0],
                "batch_id": row[1],
                "project": row[2] or "",
                "conclusion_id": row[3],
                "report_no": row[4] or "",
                "short_name": row[5] or "",
                "action": row[6] or "",
                "from_status": row[7] or "",
                "to_status": row[8] or "",
                "message": row[9] or "",
                "created_at": row[10],
            }
            for row in rows
        ]


workflow_store = WorkflowStore()
