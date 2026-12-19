"""Strongly typed shared state for the AgentOS LangGraph workflow."""

from typing import Optional, TypedDict


class AgentOSState(TypedDict, total=False):
    """Shared state passed across all nodes in the AgentOS StateGraph."""

    task_id: str
    user_instruction: str
    task_type: str
    execution_mode: str
    document_path: Optional[str]
    output_filename: Optional[str]
    execution_plan: list[str]
    math_expression: Optional[str]
    current_agent: str
    research_results: str
    analysis_results: str
    final_output: str
    execution_logs: list[str]
    approval_status: str  # not_required | pending | approved | rejected
    approval_id: Optional[str]
    rejection_reason: Optional[str]
    errors: list[str]
    retry_count: int
    max_retries: int
    completed: bool
