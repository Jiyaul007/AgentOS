"""Data access repository for AgentOS SQLite tables."""

import json
import uuid
from typing import Any, Optional

from memory.database import DatabaseManager, utc_now_iso


class AgentOSRepository:
    """Repository providing structured CRUD operations over AgentOS SQLite tables."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Tasks
    # ------------------------------------------------------------------
    def create_task(
        self,
        user_instruction: str,
        title: Optional[str] = None,
        task_type: str = "general",
        execution_mode: str = "standard",
        document_path: Optional[str] = None,
        output_file_path: Optional[str] = None,
    ) -> dict[str, Any]:
        task_id = str(uuid.uuid4())
        now = utc_now_iso()
        clean_title = (title or user_instruction.strip()[:80] or "Untitled Task").strip()
        with self.db.connection() as conn:
            conn.execute(
                """
                INSERT INTO tasks (
                    id, title, user_instruction, task_type, execution_mode,
                    status, document_path, output_file_path, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?)
                """,
                (
                    task_id,
                    clean_title,
                    user_instruction,
                    task_type,
                    execution_mode,
                    document_path,
                    output_file_path,
                    now,
                    now,
                ),
            )
        return self.get_task(task_id)  # type: ignore[return-value]

    def get_task(self, task_id: str) -> Optional[dict[str, Any]]:
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            return dict(row) if row else None

    def list_tasks(self, limit: int = 100, status: Optional[str] = None) -> list[dict[str, Any]]:
        with self.db.connection() as conn:
            if status:
                rows = conn.execute(
                    "SELECT * FROM tasks WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                    (status, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [dict(r) for r in rows]

    def update_task(self, task_id: str, **fields: Any) -> Optional[dict[str, Any]]:
        if not fields:
            return self.get_task(task_id)
        allowed = {
            "title",
            "task_type",
            "execution_mode",
            "status",
            "document_path",
            "output_file_path",
            "final_output",
            "error_message",
            "retry_count",
            "duration_seconds",
            "completed_at",
        }
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return self.get_task(task_id)
        updates["updated_at"] = utc_now_iso()
        set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
        values = list(updates.values()) + [task_id]
        with self.db.connection() as conn:
            conn.execute(f"UPDATE tasks SET {set_clause} WHERE id = ?", values)
        return self.get_task(task_id)

    def delete_task(self, task_id: str) -> bool:
        with self.db.connection() as conn:
            cur = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            return cur.rowcount > 0

    def get_task_stats(self) -> dict[str, int]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) AS cnt FROM tasks GROUP BY status"
            ).fetchall()
            counts = {r["status"]: int(r["cnt"]) for r in rows}
            total = sum(counts.values())
            return {
                "total": total,
                "completed": counts.get("completed", 0),
                "running": counts.get("running", 0) + counts.get("waiting_approval", 0),
                "failed": counts.get("failed", 0) + counts.get("rejected", 0),
                "pending": counts.get("pending", 0),
            }

    # ------------------------------------------------------------------
    # Agent Executions
    # ------------------------------------------------------------------
    def start_agent_execution(
        self, task_id: str, agent_name: str, role: str, input_summary: str = ""
    ) -> int:
        now = utc_now_iso()
        with self.db.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO agent_executions (
                    task_id, agent_name, role, status, input_summary, started_at
                )
                VALUES (?, ?, ?, 'running', ?, ?)
                """,
                (task_id, agent_name, role, input_summary[:1000], now),
            )
            return int(cur.lastrowid)

    def finish_agent_execution(
        self,
        execution_id: int,
        status: str,
        output_summary: str = "",
        error_message: Optional[str] = None,
        duration_seconds: Optional[float] = None,
    ) -> None:
        now = utc_now_iso()
        with self.db.connection() as conn:
            conn.execute(
                """
                UPDATE agent_executions
                SET status = ?, output_summary = ?, error_message = ?,
                    duration_seconds = ?, completed_at = ?
                WHERE id = ?
                """,
                (
                    status,
                    output_summary[:2000],
                    error_message,
                    duration_seconds,
                    now,
                    execution_id,
                ),
            )

    def list_agent_executions(
        self, task_id: Optional[str] = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        with self.db.connection() as conn:
            if task_id:
                rows = conn.execute(
                    "SELECT * FROM agent_executions WHERE task_id = ? ORDER BY id ASC LIMIT ?",
                    (task_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM agent_executions ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [dict(r) for r in rows]

    def get_agent_summary_stats(self) -> dict[str, dict[str, Any]]:
        with self.db.connection() as conn:
            rows = conn.execute(
                """
                SELECT agent_name,
                       COUNT(*) AS total_runs,
                       MAX(started_at) AS last_execution
                FROM agent_executions
                GROUP BY agent_name
                """
            ).fetchall()
            stats: dict[str, dict[str, Any]] = {}
            for r in rows:
                latest = conn.execute(
                    """
                    SELECT status, input_summary
                    FROM agent_executions
                    WHERE agent_name = ?
                    ORDER BY id DESC LIMIT 1
                    """,
                    (r["agent_name"],),
                ).fetchone()
                stats[r["agent_name"]] = {
                    "total_runs": int(r["total_runs"]),
                    "last_execution": r["last_execution"],
                    "status": latest["status"] if latest else "idle",
                    "current_assignment": latest["input_summary"] if latest else "",
                }
            return stats

    # ------------------------------------------------------------------
    # Memories
    # ------------------------------------------------------------------
    def add_memory(
        self,
        content: str,
        category: str = "summary",
        task_id: Optional[str] = None,
        approved_by_user: bool = True,
    ) -> int:
        now = utc_now_iso()
        with self.db.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO memories (task_id, category, content, approved_by_user, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (task_id, category, content.strip(), 1 if approved_by_user else 0, now),
            )
            return int(cur.lastrowid)

    def list_memories(
        self,
        search_query: Optional[str] = None,
        category: Optional[str] = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if category and category != "all":
            clauses.append("category = ?")
            params.append(category)
        if search_query and search_query.strip():
            clauses.append("content LIKE ?")
            params.append(f"%{search_query.strip()}%")
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        with self.db.connection() as conn:
            rows = conn.execute(
                f"SELECT * FROM memories {where_sql} ORDER BY created_at DESC LIMIT ?",
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    def delete_memory(self, memory_id: int) -> bool:
        with self.db.connection() as conn:
            cur = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Approvals
    # ------------------------------------------------------------------
    def create_approval(
        self,
        task_id: str,
        agent_name: str,
        action_type: str,
        explanation: str,
        target_resource: Optional[str] = None,
        payload: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        approval_id = str(uuid.uuid4())
        now = utc_now_iso()
        payload_json = json.dumps(payload or {})
        with self.db.connection() as conn:
            conn.execute(
                """
                INSERT INTO approvals (
                    id, task_id, agent_name, action_type, target_resource,
                    explanation, payload_json, status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)
                """,
                (
                    approval_id,
                    task_id,
                    agent_name,
                    action_type,
                    target_resource,
                    explanation,
                    payload_json,
                    now,
                ),
            )
        return self.get_approval(approval_id)  # type: ignore[return-value]

    def get_approval(self, approval_id: str) -> Optional[dict[str, Any]]:
        with self.db.connection() as conn:
            row = conn.execute("SELECT * FROM approvals WHERE id = ?", (approval_id,)).fetchone()
            return dict(row) if row else None

    def list_approvals(
        self, status: Optional[str] = None, task_id: Optional[str] = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if status:
            clauses.append("status = ?")
            params.append(status)
        if task_id:
            clauses.append("task_id = ?")
            params.append(task_id)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        with self.db.connection() as conn:
            rows = conn.execute(
                f"SELECT * FROM approvals {where_sql} ORDER BY created_at DESC LIMIT ?",
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    def decide_approval(
        self, approval_id: str, approved: bool, rejection_reason: Optional[str] = None
    ) -> Optional[dict[str, Any]]:
        status = "approved" if approved else "rejected"
        now = utc_now_iso()
        with self.db.connection() as conn:
            conn.execute(
                """
                UPDATE approvals
                SET status = ?, rejection_reason = ?, decided_at = ?
                WHERE id = ?
                """,
                (status, rejection_reason, now, approval_id),
            )
        return self.get_approval(approval_id)

    # ------------------------------------------------------------------
    # Execution Logs
    # ------------------------------------------------------------------
    def add_log(
        self,
        task_id: str,
        message: str,
        level: str = "INFO",
        agent_name: Optional[str] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> int:
        now = utc_now_iso()
        details_json = json.dumps(details) if details else None
        with self.db.connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO execution_logs (task_id, agent_name, level, message, details_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (task_id, agent_name, level.upper(), message, details_json, now),
            )
            return int(cur.lastrowid)

    def list_logs(self, task_id: Optional[str] = None, limit: int = 200) -> list[dict[str, Any]]:
        with self.db.connection() as conn:
            if task_id:
                rows = conn.execute(
                    "SELECT * FROM execution_logs WHERE task_id = ? ORDER BY id ASC LIMIT ?",
                    (task_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM execution_logs ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Application Settings
    # ------------------------------------------------------------------
    def get_setting(self, key: str, default: Optional[str] = None) -> Optional[str]:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT value FROM application_settings WHERE key = ?", (key,)
            ).fetchone()
            return str(row["value"]) if row else default

    def set_setting(self, key: str, value: str) -> None:
        now = utc_now_iso()
        with self.db.connection() as conn:
            conn.execute(
                """
                INSERT INTO application_settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (key, str(value), now),
            )

    def get_all_settings(self) -> dict[str, str]:
        with self.db.connection() as conn:
            rows = conn.execute("SELECT key, value FROM application_settings").fetchall()
            return {r["key"]: r["value"] for r in rows}
