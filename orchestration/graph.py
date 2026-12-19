"""LangGraph StateGraph assembly for AgentOS."""

from typing import Any, Optional
from langchain_core.language_models import BaseChatModel
from langgraph.graph import END, START, StateGraph

from human_approval.approval_service import ApprovalService
from memory.repository import AgentOSRepository
from orchestration.nodes import build_nodes
from orchestration.routing import (
    route_after_analysis,
    route_after_research,
    route_after_validation,
    route_after_writer,
)
from orchestration.state import AgentOSState


def compile_agentos_graph(
    llm: BaseChatModel,
    repo: AgentOSRepository,
    approval_service: ApprovalService,
    checkpointer: Optional[Any] = None,
    memory_enabled: bool = True,
):
    """Build and compile the AgentOS multi-agent StateGraph."""
    nodes = build_nodes(
        llm=llm,
        repo=repo,
        approval_service=approval_service,
        memory_enabled=memory_enabled,
    )

    builder = StateGraph(AgentOSState)
    for name, fn in nodes.items():
        builder.add_node(name, fn)

    builder.add_edge(START, "supervisor")
    builder.add_edge("supervisor", "task_planner")
    builder.add_edge("task_planner", "research_agent")

    builder.add_conditional_edges(
        "research_agent",
        route_after_research,
        {
            "research_agent": "research_agent",
            "analysis_agent": "analysis_agent",
            "result_validation": "result_validation",
        },
    )
    builder.add_conditional_edges(
        "analysis_agent",
        route_after_analysis,
        {
            "analysis_agent": "analysis_agent",
            "writer_agent": "writer_agent",
            "result_validation": "result_validation",
        },
    )
    builder.add_conditional_edges(
        "writer_agent",
        route_after_writer,
        {
            "writer_agent": "writer_agent",
            "approval_check": "approval_check",
            "result_validation": "result_validation",
        },
    )

    builder.add_edge("approval_check", "result_validation")

    builder.add_conditional_edges(
        "result_validation",
        route_after_validation,
        {
            "memory_persistence": "memory_persistence",
            "__end__": END,
        },
    )
    builder.add_edge("memory_persistence", END)

    return builder.compile(checkpointer=checkpointer)
