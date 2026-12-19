"""Workflow execution and pause/resume service for AgentOS."""

import time
from typing import Any, Optional
from langchain_core.language_models import BaseChatModel
from langgraph.types import Command

from human_approval.approval_service import ApprovalService
from memory.checkpoints import get_sqlite_checkpointer
from memory.database import utc_now_iso
from memory.repository import AgentOSRepository
from orchestration.graph import compile_agentos_graph
from services.llm_service import LLMConnectionError, LLMService


class ExecutionService:
    """Executes and resumes LangGraph multi-agent workflows with persistent checkpointing."""

    def __init__(self, repo: AgentOSRepository, checkpoint_db_path: Optional[str] = None) -> None:
        self.repo = repo
        self.approval_service = ApprovalService(repo)
        self.checkpoint_db_path = checkpoint_db_path

    def _resolve_runtime_config(self) -> tuple[str, int, bool]:
        settings_map = self.repo.get_all_settings()
        model_name = settings_map.get("active_model")
        max_retries = int(settings_map.get("max_retries", "2"))
        memory_enabled = settings_map.get("memory_enabled", "true").lower() == "true"
        return model_name or "qwen2.5:1.5b", max_retries, memory_enabled

    def execute_task(self, task_id: str, llm: Optional[BaseChatModel] = None) -> dict[str, Any]:
        """Run a task from start through the LangGraph workflow."""
        task = self.repo.get_task(task_id)
        if not task:
            raise ValueError(f"Task '{task_id}' not found.")

        model_name, max_retries, memory_enabled = self._resolve_runtime_config()
        start = time.perf_counter()

        try:
            active_llm = llm or LLMService().get_llm(model_name=model_name)
        except LLMConnectionError as exc:
            self.repo.update_task(task_id, status="failed", error_message=str(exc))
            self.repo.add_log(task_id, message=str(exc), level="ERROR", agent_name="LLMService")
            return {"status": "failed", "error": str(exc), "task_id": task_id}

        self.repo.update_task(task_id, status="running", error_message=None)
        self.repo.add_log(
            task_id,
            message=f"Starting workflow execution (model={model_name}, max_retries={max_retries}).",
            level="INFO",
            agent_name="Orchestrator",
        )

        initial_state = {
            "task_id": task_id,
            "user_instruction": task["user_instruction"],
            "task_type": task.get("task_type", "general"),
            "execution_mode": task.get("execution_mode", "standard"),
            "document_path": task.get("document_path"),
            "output_filename": task.get("output_file_path"),
            "execution_plan": [],
            "current_agent": "Supervisor Agent",
            "research_results": "",
            "analysis_results": "",
            "final_output": "",
            "execution_logs": [],
            "approval_status": "not_required",
            "errors": [],
            "retry_count": 0,
            "max_retries": max_retries,
            "completed": False,
        }

        try:
            with get_sqlite_checkpointer(self.checkpoint_db_path) as checkpointer:
                graph = compile_agentos_graph(
                    llm=active_llm,
                    repo=self.repo,
                    approval_service=self.approval_service,
                    checkpointer=checkpointer,
                    memory_enabled=memory_enabled,
                )
                config = {"configurable": {"thread_id": task_id}}
                result = graph.invoke(initial_state, config=config)

            elapsed = round(time.perf_counter() - start, 3)
            if "__interrupt__" in result and result["__interrupt__"]:
                self.repo.update_task(task_id, status="waiting_approval", duration_seconds=elapsed)
                return {
                    "status": "waiting_approval",
                    "task_id": task_id,
                    "interrupt": result["__interrupt__"],
                    "state": result,
                }

            updated_task = self.repo.get_task(task_id) or {}
            final_status = updated_task.get("status", "completed")
            if final_status == "completed":
                self.repo.update_task(
                    task_id, duration_seconds=elapsed, completed_at=utc_now_iso()
                )
            else:
                self.repo.update_task(task_id, duration_seconds=elapsed)

            return {
                "status": final_status,
                "task_id": task_id,
                "state": result,
            }
        except Exception as exc:
            elapsed = round(time.perf_counter() - start, 3)
            self.repo.update_task(
                task_id,
                status="failed",
                error_message=str(exc),
                duration_seconds=elapsed,
            )
            self.repo.add_log(
                task_id,
                message=f"Workflow crashed: {exc}",
                level="ERROR",
                agent_name="Orchestrator",
            )
            return {"status": "failed", "task_id": task_id, "error": str(exc)}

    def resume_after_approval(
        self,
        approval_id: str,
        approved: bool,
        rejection_reason: str = "",
        llm: Optional[BaseChatModel] = None,
    ) -> dict[str, Any]:
        """Record an operator decision and resume the paused LangGraph workflow."""
        approval = self.repo.get_approval(approval_id)
        if not approval:
            raise ValueError(f"Approval '{approval_id}' not found.")

        task_id = approval["task_id"]
        if approved:
            self.approval_service.approve(approval_id)
        else:
            self.approval_service.reject(approval_id, reason=rejection_reason or "Rejected by user.")

        model_name, _, memory_enabled = self._resolve_runtime_config()
        start = time.perf_counter()
        active_llm = llm or LLMService().get_llm(model_name=model_name)

        try:
            with get_sqlite_checkpointer(self.checkpoint_db_path) as checkpointer:
                graph = compile_agentos_graph(
                    llm=active_llm,
                    repo=self.repo,
                    approval_service=self.approval_service,
                    checkpointer=checkpointer,
                    memory_enabled=memory_enabled,
                )
                config = {"configurable": {"thread_id": task_id}}
                result = graph.invoke(
                    Command(resume={"approved": approved, "reason": rejection_reason}),
                    config=config,
                )

            elapsed = round(time.perf_counter() - start, 3)
            updated_task = self.repo.get_task(task_id) or {}
            final_status = updated_task.get("status", "completed")
            if final_status == "completed":
                self.repo.update_task(
                    task_id, duration_seconds=elapsed, completed_at=utc_now_iso()
                )
            else:
                self.repo.update_task(task_id, duration_seconds=elapsed)

            return {"status": final_status, "task_id": task_id, "state": result}
        except Exception as exc:
            elapsed = round(time.perf_counter() - start, 3)
            self.repo.update_task(
                task_id,
                status="failed",
                error_message=str(exc),
                duration_seconds=elapsed,
            )
            self.repo.add_log(
                task_id,
                message=f"Resume failed: {exc}",
                level="ERROR",
                agent_name="Orchestrator",
            )
            return {"status": "failed", "task_id": task_id, "error": str(exc)}
