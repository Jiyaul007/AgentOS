"""Agent Workspace — AI Orchestration Workspace."""

import html
import streamlit as st

from memory.repository import AgentOSRepository
from ui.components import badge_html, page_header, render_html


AGENT_PROFILES = [
    {
        "db_name": "Supervisor Agent",
        "name": "Supervisor",
        "role": "Workflow Manager & Task Orchestrator",
        "color": "#7C5CFF",
        "icon": "◈",
        "description": "Classifies natural-language instructions, creates execution plans, and coordinates sequential handoffs.",
        "capabilities": ["Task Classification", "Planning", "Retry Control", "Consolidation"],
    },
    {
        "db_name": "Research Agent",
        "name": "Researcher",
        "role": "Information Gatherer & Tool Executor",
        "color": "#38BDF8",
        "icon": "⌕",
        "description": "Reads TXT, Markdown, and PDF documents, executes safe calculator and search tools, and extracts facts.",
        "capabilities": ["TXT/MD/PDF Reader", "Keyword Search", "AST Calculator", "Memory Lookup"],
    },
    {
        "db_name": "Analysis Agent",
        "name": "Analyst",
        "role": "Pattern & Gap Analyst",
        "color": "#10B981",
        "icon": "▤",
        "description": "Evaluates research findings, identifies missing requirements, and separates verified facts from assumptions.",
        "capabilities": ["Gap Detection", "Pattern Analysis", "Fact Verification", "Comparison"],
    },
    {
        "db_name": "Writer Agent",
        "name": "Writer",
        "role": "Report & Document Synthesizer",
        "color": "#F59E0B",
        "icon": "✎",
        "description": "Generates structured, accurate Markdown reports from research and analysis outputs.",
        "capabilities": ["Markdown Reports", "Executive Summaries", "Safe File Output"],
    },
]


def render_agents(repo: AgentOSRepository) -> None:
    page_header(
        "WORKFORCE",
        "Agent Workspace",
        "Operational status, execution counts, and capabilities for your four specialized AI agents.",
    )

    stats = repo.get_agent_summary_stats()
    cols = st.columns(2)
    for idx, agent in enumerate(AGENT_PROFILES):
        s = stats.get(agent["db_name"], {})
        status = s.get("status", "ready")
        badge = badge_html("ready" if status in ("idle", "completed") else status, "Ready" if status in ("idle", "completed") else None)
        runs = s.get("total_runs", 0)
        last_exec = s.get("last_execution") or "Standby"
        if last_exec != "Standby":
            last_exec = last_exec[:16].replace("T", " ")
        assignment = s.get("current_assignment") or "Ready for next task."
        pills = " ".join(f'<span class="aos-pill">{html.escape(c)}</span>' for c in agent["capabilities"])

        with cols[idx % 2]:
            render_html(
                f'<div class="aos-card">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.4rem;">'
                f'<div style="font-size:1.05rem;font-weight:700;color:#F1F5F9;"><span style="color:{agent["color"]};">{agent["icon"]}</span> {agent["name"]}</div>'
                f'{badge}'
                f'</div>'
                f'<div style="font-size:0.82rem;color:#94A3B8;margin-bottom:0.45rem;">{html.escape(agent["role"])}</div>'
                f'<div style="font-size:0.85rem;color:#CBD5E1;margin-bottom:0.75rem;">{html.escape(agent["description"])}</div>'
                f'<div style="font-size:0.78rem;color:#94A3B8;border-top:1px solid #222738;padding-top:0.55rem;margin-bottom:0.55rem;">'
                f'⚡ <strong style="color:#F1F5F9;">{runs}</strong> executions &nbsp;·&nbsp; ◷ Last run: <strong style="color:#F1F5F9;">{html.escape(last_exec)}</strong><br>'
                f'Last assignment: {html.escape(assignment[:120])}'
                f'</div>'
                f'<div>{pills}</div>'
                f'</div>'
            )
