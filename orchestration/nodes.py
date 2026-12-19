"""LangGraph node implementations for AgentOS."""

import time
from typing import Any
from langchain_core.language_models import BaseChatModel
from langgraph.types import interrupt

from agents.analyst import run_analyst
from agents.researcher import run_researcher
from agents.supervisor import run_supervisor
from agents.writer import run_writer
from human_approval.approval_service import ApprovalService
from memory.repository import AgentOSRepository
from orchestration.state import AgentOSState
from tools.file_reader import check_output_write, write_safe_output


def build_nodes(
    llm: BaseChatModel,
    repo: AgentOSRepository,
    approval_service: ApprovalService,
    memory_enabled: bool = True,
) -> dict[str, Any]:
    """Create bound node callables sharing a single LLM, repository, and approval service."""

    def _append_log(state: AgentOSState, agent: str, message: str, level: str = "INFO") -> list[str]:
        task_id = state["task_id"]
        repo.add_log(task_id=task_id, agent_name=agent, level=level, message=message)
        logs = list(state.get("execution_logs") or [])
        logs.append(f"[{level}] {agent}: {message}")
        return logs

    def supervisor_node(state: AgentOSState) -> dict[str, Any]:
        task_id = state["task_id"]
        start = time.perf_counter()
        exec_id = repo.start_agent_execution(
            task_id, "Supervisor Agent", "Orchestrator", state["user_instruction"]
        )
        try:
            result = run_supervisor(
                llm=llm,
                user_instruction=state["user_instruction"],
                has_document=bool(state.get("document_path")),
            )
            elapsed = round(time.perf_counter() - start, 3)
            repo.update_task(task_id, task_type=result["task_type"], status="running")
            repo.finish_agent_execution(
                exec_id,
                status="completed",
                output_summary=f"Classified as '{result['task_type']}' with {len(result['plan'])} steps.",
                duration_seconds=elapsed,
            )
            logs = _append_log(
                state,
                "Supervisor Agent",
                f"Classified task as '{result['task_type']}'. Plan: {'; '.join(result['plan'])}",
            )
            return {
                "current_agent": "Supervisor Agent",
                "task_type": result["task_type"],
                "execution_plan": result["plan"],
                "math_expression": result.get("math_expression"),
                "errors": [],
                "execution_logs": logs,
            }
        except Exception as exc:
            elapsed = round(time.perf_counter() - start, 3)
            repo.finish_agent_execution(
                exec_id, status="failed", error_message=str(exc), duration_seconds=elapsed
            )
            logs = _append_log(state, "Supervisor Agent", f"Failed: {exc}", level="ERROR")
            return {
                "current_agent": "Supervisor Agent",
                "errors": [str(exc)],
                "execution_logs": logs,
            }

    def task_planner_node(state: AgentOSState) -> dict[str, Any]:
        plan = state.get("execution_plan") or ["Research", "Analyze", "Write report"]
        logs = _append_log(
            state,
            "Task Planner",
            f"Prepared {len(plan)}-step sequential workflow.",
        )
        return {
            "current_agent": "Task Planner",
            "execution_plan": plan,
            "execution_logs": logs,
        }

    def research_node(state: AgentOSState) -> dict[str, Any]:
        task_id = state["task_id"]
        start = time.perf_counter()
        exec_id = repo.start_agent_execution(
            task_id, "Research Agent", "Information Gatherer", state["user_instruction"]
        )
        try:
            memories = []
            if state.get("task_type") == "memory_summary" or "memory" in state["user_instruction"].lower():
                memories = repo.list_memories(limit=10)

            res = run_researcher(
                llm=llm,
                user_instruction=state["user_instruction"],
                document_path=state.get("document_path"),
                math_expression=state.get("math_expression"),
                memories=memories,
            )
            elapsed = round(time.perf_counter() - start, 3)
            if not res["ok"]:
                raise RuntimeError(res["error"] or "Research failed.")

            for tlog in res.get("tool_logs", []):
                repo.add_log(task_id=task_id, agent_name="Research Agent", level="INFO", message=tlog)

            repo.finish_agent_execution(
                exec_id,
                status="completed",
                output_summary=res["summary"][:600],
                duration_seconds=elapsed,
            )
            logs = _append_log(state, "Research Agent", "Completed research and tool extraction.")
            return {
                "current_agent": "Research Agent",
                "research_results": res["summary"],
                "errors": [],
                "execution_logs": logs,
            }
        except Exception as exc:
            elapsed = round(time.perf_counter() - start, 3)
            retries = int(state.get("retry_count", 0)) + 1
            repo.finish_agent_execution(
                exec_id, status="failed", error_message=str(exc), duration_seconds=elapsed
            )
            repo.update_task(task_id, retry_count=retries)
            logs = _append_log(
                state,
                "Research Agent",
                f"Attempt {retries} failed: {exc}",
                level="ERROR",
            )
            return {
                "current_agent": "Research Agent",
                "retry_count": retries,
                "errors": [str(exc)],
                "execution_logs": logs,
            }

    def analysis_node(state: AgentOSState) -> dict[str, Any]:
        task_id = state["task_id"]
        start = time.perf_counter()
        exec_id = repo.start_agent_execution(
            task_id, "Analysis Agent", "Pattern & Gap Analyst", "Analyze research findings"
        )
        try:
            res = run_analyst(
                llm=llm,
                user_instruction=state["user_instruction"],
                research_results=state.get("research_results", ""),
                task_type=state.get("task_type", "general"),
            )
            elapsed = round(time.perf_counter() - start, 3)
            if not res["ok"]:
                raise RuntimeError(res["error"] or "Analysis failed.")

            repo.finish_agent_execution(
                exec_id,
                status="completed",
                output_summary=res["analysis"][:600],
                duration_seconds=elapsed,
            )
            logs = _append_log(state, "Analysis Agent", "Completed structured analysis.")
            return {
                "current_agent": "Analysis Agent",
                "analysis_results": res["analysis"],
                "errors": [],
                "execution_logs": logs,
            }
        except Exception as exc:
            elapsed = round(time.perf_counter() - start, 3)
            retries = int(state.get("retry_count", 0)) + 1
            repo.finish_agent_execution(
                exec_id, status="failed", error_message=str(exc), duration_seconds=elapsed
            )
            repo.update_task(task_id, retry_count=retries)
            logs = _append_log(
                state,
                "Analysis Agent",
                f"Attempt {retries} failed: {exc}",
                level="ERROR",
            )
            return {
                "current_agent": "Analysis Agent",
                "retry_count": retries,
                "errors": [str(exc)],
                "execution_logs": logs,
            }

    def writer_node(state: AgentOSState) -> dict[str, Any]:
        task_id = state["task_id"]
        start = time.perf_counter()
        exec_id = repo.start_agent_execution(
            task_id, "Writer Agent", "Report Synthesizer", "Generate Markdown output"
        )
        try:
            res = run_writer(
                llm=llm,
                user_instruction=state["user_instruction"],
                research_results=state.get("research_results", ""),
                analysis_results=state.get("analysis_results", ""),
            )
            elapsed = round(time.perf_counter() - start, 3)
            if not res["ok"]:
                raise RuntimeError(res["error"] or "Writer failed.")

            repo.finish_agent_execution(
                exec_id,
                status="completed",
                output_summary=res["report"][:600],
                duration_seconds=elapsed,
            )
            logs = _append_log(state, "Writer Agent", "Generated final Markdown report.")
            return {
                "current_agent": "Writer Agent",
                "final_output": res["report"],
                "errors": [],
                "execution_logs": logs,
            }
        except Exception as exc:
            elapsed = round(time.perf_counter() - start, 3)
            retries = int(state.get("retry_count", 0)) + 1
            repo.finish_agent_execution(
                exec_id, status="failed", error_message=str(exc), duration_seconds=elapsed
            )
            repo.update_task(task_id, retry_count=retries)
            logs = _append_log(
                state,
                "Writer Agent",
                f"Attempt {retries} failed: {exc}",
                level="ERROR",
            )
            return {
                "current_agent": "Writer Agent",
                "retry_count": retries,
                "errors": [str(exc)],
                "execution_logs": logs,
            }

    def approval_check_node(state: AgentOSState) -> dict[str, Any]:
        task_id = state["task_id"]
        output_filename = state.get("output_filename")
        requires_approval = False
        action_type = "consequential_op"
        explanation = ""
        target_resource = None

        if output_filename:
            check = check_output_write(output_filename)
            if not check["ok"]:
                logs = _append_log(state, "Approval Check", check["error"], level="ERROR")
                return {
                    "errors": [check["error"]],
                    "approval_status": "not_required",
                    "execution_logs": logs,
                }
            if check["exists"]:
                requires_approval = True
                action_type = "overwrite_file"
                target_resource = check["target_path"]
                explanation = (
                    f"Output file '{check['filename']}' already exists in outputs/. "
                    "Approve to overwrite it with the newly generated report."
                )

        if not requires_approval and state.get("execution_mode") == "require_approval":
            requires_approval = True
            action_type = "consequential_op"
            target_resource = output_filename or "task_finalization"
            explanation = "Strict approval mode is enabled. Approve to finalize and save this task output."

        if not requires_approval:
            logs = _append_log(state, "Approval Check", "No human approval required.")
            return {"approval_status": "not_required", "execution_logs": logs}

        # Reuse existing approval record on LangGraph resume, or create a new one
        approval_id = state.get("approval_id")
        if not approval_id:
            existing = repo.list_approvals(task_id=task_id, limit=1)
            if existing:
                approval_id = existing[0]["id"]
            else:
                approval = approval_service.request_approval(
                    task_id=task_id,
                    agent_name="Writer Agent",
                    action_type=action_type,
                    explanation=explanation,
                    target_resource=target_resource,
                    payload={"output_filename": output_filename},
                )
                approval_id = approval["id"]

        # Pause graph execution until resumed with operator decision
        decision = interrupt(
            {
                "approval_id": approval_id,
                "task_id": task_id,
                "action_type": action_type,
                "target_resource": target_resource,
                "explanation": explanation,
            }
        )

        approved = bool(decision.get("approved", False)) if isinstance(decision, dict) else False
        reason = (
            str(decision.get("reason", "")) if isinstance(decision, dict) else "Rejected by user."
        )
        if approved:
            logs = _append_log(state, "Approval Check", "Human operator approved the action.")
            return {
                "approval_id": approval_id,
                "approval_status": "approved",
                "execution_logs": logs,
            }
        else:
            logs = _append_log(
                state,
                "Approval Check",
                f"Human operator rejected the action: {reason}",
                level="WARNING",
            )
            return {
                "approval_id": approval_id,
                "approval_status": "rejected",
                "rejection_reason": reason,
                "execution_logs": logs,
            }

    def result_validation_node(state: AgentOSState) -> dict[str, Any]:
        task_id = state["task_id"]
        errors = state.get("errors") or []
        approval_status = state.get("approval_status", "not_required")

        if approval_status == "rejected":
            reason = state.get("rejection_reason") or "Action rejected by human operator."
            repo.update_task(
                task_id,
                status="rejected",
                error_message=reason,
                final_output=state.get("final_output", ""),
            )
            logs = _append_log(
                state,
                "Result Validation",
                f"Task halted because operation was rejected: {reason}",
                level="WARNING",
            )
            return {"completed": False, "execution_logs": logs}

        if errors:
            err_text = "; ".join(errors)
            repo.update_task(task_id, status="failed", error_message=err_text)
            logs = _append_log(
                state,
                "Result Validation",
                f"Task failed after validation: {err_text}",
                level="ERROR",
            )
            return {"completed": False, "execution_logs": logs}

        final_output = state.get("final_output", "").strip()
        if not final_output:
            err_text = "Final output is empty."
            repo.update_task(task_id, status="failed", error_message=err_text)
            logs = _append_log(state, "Result Validation", err_text, level="ERROR")
            return {"completed": False, "errors": [err_text], "execution_logs": logs}

        output_filename = state.get("output_filename")
        saved_path = None
        if output_filename:
            write_res = write_safe_output(
                filename=output_filename,
                content=final_output,
                allow_overwrite=(approval_status == "approved"),
            )
            if not write_res["ok"]:
                repo.update_task(task_id, status="failed", error_message=write_res["error"])
                logs = _append_log(state, "Result Validation", write_res["error"], level="ERROR")
                return {
                    "completed": False,
                    "errors": [write_res["error"]],
                    "execution_logs": logs,
                }
            saved_path = write_res["target_path"]
            _append_log(state, "Result Validation", f"Saved output file to {saved_path}")

        repo.update_task(
            task_id,
            status="completed",
            final_output=final_output,
            output_file_path=saved_path,
        )
        logs = _append_log(state, "Result Validation", "Result validated successfully.")
        return {"completed": True, "execution_logs": logs}

    def memory_persistence_node(state: AgentOSState) -> dict[str, Any]:
        task_id = state["task_id"]
        if memory_enabled and state.get("completed"):
            snippet = (state.get("final_output") or "")[:500].strip()
            summary = f"Task: {state['user_instruction'][:120]} | Outcome: {snippet}"
            repo.add_memory(
                content=summary,
                category="summary",
                task_id=task_id,
                approved_by_user=True,
            )
            logs = _append_log(state, "Memory Persistence", "Saved task summary to SQLite memory.")
        else:
            logs = _append_log(state, "Memory Persistence", "Memory persistence skipped.")
        return {"execution_logs": logs}

    return {
        "supervisor": supervisor_node,
        "task_planner": task_planner_node,
        "research_agent": research_node,
        "analysis_agent": analysis_node,
        "writer_agent": writer_node,
        "approval_check": approval_check_node,
        "result_validation": result_validation_node,
        "memory_persistence": memory_persistence_node,
    }
