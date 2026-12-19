"""Holographic Workflow Table — Blueprint Grid Orchestration Canvas."""

import html
import streamlit as st

from memory.repository import AgentOSRepository
from ui.components import page_header, section_title


WORKFLOW_STAGES = [
    ("supervisor", "SUPERVISOR", "Supervisor Agent", 40, 80),
    ("planner", "TASK PLANNER", "Supervisor Agent", 220, 80),
    ("researcher", "RESEARCHER", "Research Agent", 400, 80),
    ("analyst", "ANALYST", "Analysis Agent", 580, 80),
    ("writer", "WRITER", "Writer Agent", 760, 80),
    ("approval", "APPROVAL GATE", None, 580, 220),
    ("validation", "VALIDATION", None, 400, 220),
    ("memory", "MEMORY DB", None, 220, 220),
]

STATUS_COLORS = {
    "completed": "#49E3A1",
    "running": "#56D9FF",
    "waiting_approval": "#FFB547",
    "failed": "#FF414D",
    "rejected": "#FF414D",
    "idle": "#303A42",
}


def render_workflow_table(repo: AgentOSRepository) -> None:
    page_header(
        "HOLOGRAPHIC WORKFLOW TABLE",
        "Engineering blueprint of the sequential LangGraph StateGraph topology and live node telemetry.",
        tag="BLUEPRINT TOPOLOGY // VISUAL CANVAS",
    )

    tasks = repo.list_tasks(limit=30)
    ctrl1, ctrl2, ctrl3 = st.columns([3, 1, 2])
    with ctrl1:
        if tasks:
            opts = {f"{t['title'][:45]} ({t['status'].upper()}) — {t['id'][:8]}": t["id"] for t in tasks}
            sel = st.selectbox("Inspect Mission Telemetry (Functional)", list(opts.keys()))
            selected_task = repo.get_task(opts[sel])
        else:
            selected_task = None
            st.info("No missions recorded yet. Showing idle blueprint topology.")
    with ctrl2:
        zoom_pct = st.selectbox("Canvas Zoom (Visual)", ["100%", "75%", "125%"])
    with ctrl3:
        st.caption(
            "**Control Mode:** Mission selector displays **functional** SQLite execution state. "
            "Canvas zoom & layout are **visual-only** inspection controls."
        )

    exec_status_map: dict[str, str] = {}
    if selected_task:
        for ex in repo.list_agent_executions(task_id=selected_task["id"]):
            exec_status_map[ex["agent_name"]] = ex["status"]

    def _node_status(stage_id: str, db_agent: str | None) -> str:
        if not selected_task:
            return "idle"
        t_stat = selected_task["status"]
        if db_agent and db_agent in exec_status_map:
            return exec_status_map[db_agent]
        if stage_id == "approval":
            if t_stat == "waiting_approval":
                return "waiting_approval"
            if t_stat == "rejected":
                return "rejected"
            if t_stat == "completed":
                return "completed"
        if stage_id in ("validation", "memory") and t_stat == "completed":
            return "completed"
        if stage_id == "validation" and t_stat in ("failed", "rejected"):
            return t_stat
        return "idle"

    scale = {"75%": 0.78, "100%": 1.0, "125%": 1.22}[zoom_pct]
    svg_w = int(960 * scale)
    svg_h = int(330 * scale)

    edges = [
        (180, 110, 220, 110, "#FF8A24"),
        (360, 110, 400, 110, "#FF8A24"),
        (540, 110, 580, 110, "#56D9FF"),
        (720, 110, 760, 110, "#56D9FF"),
        (830, 140, 830, 250, "#FFB547"),
        (830, 250, 720, 250, "#FFB547"),
        (580, 250, 540, 250, "#49E3A1"),
        (400, 250, 360, 250, "#49E3A1"),
    ]

    edge_svg = "".join(
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="2" '
        f'stroke-dasharray="5 3" marker-end="url(#arrow)" />'
        for x1, y1, x2, y2, col in edges
    )

    node_svg = ""
    for sid, label, db_agent, x, y in WORKFLOW_STAGES:
        st_name = _node_status(sid, db_agent)
        border = STATUS_COLORS.get(st_name, "#303A42")
        node_svg += (
            f'<g transform="translate({x},{y})">'
            f'<rect width="140" height="60" rx="5" fill="#151B21" stroke="{border}" stroke-width="2"/>'
            f'<text x="70" y="25" text-anchor="middle" fill="#E8EEF2" font-family="Consolas, monospace" font-size="11" font-weight="700">{html.escape(label)}</text>'
            f'<text x="70" y="44" text-anchor="middle" fill="{border}" font-family="Consolas, monospace" font-size="9.5">{html.escape(st_name.upper())}</text>'
            f"</g>"
        )

    section_title("BLUEPRINT WORKSPACE")
    st.markdown(
        f'<div class="holo-canvas">'
        f'<svg width="{svg_w}" height="{svg_h}" viewBox="0 0 960 330" xmlns="http://www.w3.org/2000/svg">'
        f'<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">'
        f'<path d="M0,0 L0,6 L7,3 z" fill="#56D9FF"/></marker></defs>'
        f"{edge_svg}{node_svg}"
        f"</svg></div>",
        unsafe_allow_html=True,
    )
