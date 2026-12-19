"""Conditional routing functions for the AgentOS LangGraph workflow."""

from orchestration.state import AgentOSState


def _should_retry(state: AgentOSState) -> bool:
    errors = state.get("errors") or []
    retry_count = int(state.get("retry_count", 0))
    max_retries = int(state.get("max_retries", 2))
    return bool(errors) and retry_count <= max_retries


def route_after_research(state: AgentOSState) -> str:
    """Route after Research Agent: retry on transient error, abort to validation, or proceed to Analysis."""
    errors = state.get("errors") or []
    if errors:
        if _should_retry(state):
            return "research_agent"
        return "result_validation"
    return "analysis_agent"


def route_after_analysis(state: AgentOSState) -> str:
    """Route after Analysis Agent."""
    errors = state.get("errors") or []
    if errors:
        if _should_retry(state):
            return "analysis_agent"
        return "result_validation"
    return "writer_agent"


def route_after_writer(state: AgentOSState) -> str:
    """Route after Writer Agent."""
    errors = state.get("errors") or []
    if errors:
        if _should_retry(state):
            return "writer_agent"
        return "result_validation"
    return "approval_check"


def route_after_validation(state: AgentOSState) -> str:
    """Route after Result Validation: persist memory only when completed."""
    if state.get("completed"):
        return "memory_persistence"
    return "__end__"
