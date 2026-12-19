"""Human-in-the-loop approval service for AgentOS."""

from typing import Any, Optional

from memory.repository import AgentOSRepository


class ApprovalService:
    """Handles creation, persistence, approval, and rejection of sensitive operations."""

    def __init__(self, repo: AgentOSRepository) -> None:
        self.repo = repo

    def request_approval(
        self,
        task_id: str,
        agent_name: str,
        action_type: str,
        explanation: str,
        target_resource: Optional[str] = None,
        payload: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Persist a pending approval request and pause the task."""
        approval = self.repo.create_approval(
            task_id=task_id,
            agent_name=agent_name,
            action_type=action_type,
            explanation=explanation,
            target_resource=target_resource,
            payload=payload,
        )
        self.repo.update_task(task_id, status="waiting_approval")
        self.repo.add_log(
            task_id=task_id,
            agent_name=agent_name,
            level="WARNING",
            message=f"Approval requested ({action_type}): {explanation}",
            details={"approval_id": approval["id"], "target": target_resource},
        )
        return approval

    def approve(self, approval_id: str) -> Optional[dict[str, Any]]:
        """Approve a pending request."""
        existing = self.repo.get_approval(approval_id)
        if not existing:
            return None
        if existing["status"] != "pending":
            return existing
        updated = self.repo.decide_approval(approval_id, approved=True)
        if updated:
            self.repo.add_log(
                task_id=updated["task_id"],
                agent_name="HumanOperator",
                level="INFO",
                message=f"Approved action '{updated['action_type']}' for {updated['target_resource'] or 'task'}.",
                details={"approval_id": approval_id},
            )
        return updated

    def reject(self, approval_id: str, reason: str = "Rejected by user.") -> Optional[dict[str, Any]]:
        """Reject a pending request and mark the associated task as rejected."""
        existing = self.repo.get_approval(approval_id)
        if not existing:
            return None
        if existing["status"] != "pending":
            return existing
        clean_reason = reason.strip() or "Rejected by user."
        updated = self.repo.decide_approval(
            approval_id, approved=False, rejection_reason=clean_reason
        )
        if updated:
            self.repo.update_task(
                updated["task_id"],
                status="rejected",
                error_message=f"Operation rejected: {clean_reason}",
            )
            self.repo.add_log(
                task_id=updated["task_id"],
                agent_name="HumanOperator",
                level="WARNING",
                message=f"Rejected action '{updated['action_type']}': {clean_reason}",
                details={"approval_id": approval_id},
            )
        return updated

    def list_pending(self) -> list[dict[str, Any]]:
        return self.repo.list_approvals(status="pending")

    def list_history(self, limit: int = 100) -> list[dict[str, Any]]:
        return [a for a in self.repo.list_approvals(limit=limit) if a["status"] != "pending"]
