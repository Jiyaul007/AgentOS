"""Overview Dashboard — AI Orchestration Workspace."""

import html
import streamlit as st

from memory.database import DatabaseManager
from memory.repository import AgentOSRepository
from services.llm_service import LLMService
from ui.components import badge_html, greeting_by_hour, kpi_card, page_header, render_html


AGENT_CARDS = [
    ("Supervisor Agent", "Supervisor", "Workflow manager and task orchestrator.", "#7C5CFF", "◈"),
    ("Research Agent", "Researcher", "Gathers and consolidates relevant information.", "#38BDF8", "⌕"),
    ("Analysis Agent", "Analyst", "Analyzes data, identifies insights and gaps.", "#10B981", "▤"),
    ("Writer Agent", "Writer", "Creates well-structured reports and outputs.", "#F59E0B", "✎"),
]


def render_overview(db: DatabaseManager, repo: AgentOSRepository) -> None:
    greet = greeting_by_hour()
    page_header(
        "DASHBOARD",
        f"{greet}, Jiyaul. Your AI workforce is ready.",
        "Monitor your agents, workflows and intelligence operations.",
    )

    stats = repo.get_task_stats()
    db_health = db.health_check()
    llm_status = LLMService().check_connection(timeout=1.5)
    active_model = repo.get_setting("active_model", "qwen2.5:1.5b") or "qwen2.5:1.5b"
    agent_stats = repo.get_agent_summary_stats()

    # 5 KPI Cards
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        kpi_card("Total Tasks", stats["total"], "All time", "❖", "#94A3B8")
    with c2:
        pct = f"{int((stats['completed'] / stats['total']) * 100)}%" if stats["total"] else "0%"
        kpi_card("Completed", stats["completed"], pct, "✓", "#10B981")
    with c3:
        kpi_card("Running", stats["running"], "Active", "▷", "#38BDF8")
    with c4:
        kpi_card("Failed", stats["failed"], "Errors", "✕", "#EF4444" if stats["failed"] else "#94A3B8")
    with c5:
        kpi_card("Active Agents", 4, "Online", "◉", "#10B981")

    left_col, right_col = st.columns([7, 3])

    with left_col:
        render_html(
            '<div style="display:flex;justify-content:space-between;align-items:baseline;margin:0.5rem 0 0.6rem 0;">'
            '<div><span style="font-size:1.05rem;font-weight:700;color:#F1F5F9;">Agent Workspace</span>'
            '<div style="font-size:0.8rem;color:#94A3B8;">Your specialized AI agents, working together.</div></div>'
            '</div>'
        )

        a_cols = st.columns(4)
        for idx, (db_name, short_name, desc, color, icon) in enumerate(AGENT_CARDS):
            s = agent_stats.get(db_name, {})
            runs = s.get("total_runs", 0)
            last_run = s.get("last_execution")
            last_str = last_run[:16].replace("T", " ") if last_run else "Standby"
            status = s.get("status", "ready")
            badge = badge_html("ready" if status in ("idle", "completed") else status, "Ready" if status in ("idle", "completed") else None)
            with a_cols[idx]:
                render_html(
                    f'<div class="aos-card" style="min-height:158px;">'
                    f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.5rem;">'
                    f'<span style="font-weight:700;color:#F1F5F9;font-size:0.95rem;"><span style="color:{color};">{icon}</span> {short_name}</span>'
                    f'{badge}'
                    f'</div>'
                    f'<div style="font-size:0.78rem;color:#94A3B8;line-height:1.4;min-height:46px;">{html.escape(desc)}</div>'
                    f'<div style="font-size:0.73rem;color:#64748B;margin-top:0.6rem;border-top:1px solid #222738;padding-top:0.45rem;">'
                    f'⚡ {runs} executions<br>◷ {html.escape(last_str)}'
                    f'</div>'
                    f'</div>'
                )

        render_html(
            '<div style="margin:0.8rem 0 0.5rem 0;">'
            '<span style="font-size:1.05rem;font-weight:700;color:#F1F5F9;">Recent Task Activity</span>'
            '<div style="font-size:0.8rem;color:#94A3B8;">Latest tasks and their execution status.</div>'
            '</div>'
        )

        recent_tasks = repo.list_tasks(limit=6)
        if not recent_tasks:
            st.info("No tasks recorded yet. Open **Task Console** to submit your first task.")
        else:
            rows_html = ""
            for t in recent_tasks:
                dur = f"{t['duration_seconds']:.1f}s" if t.get("duration_seconds") is not None else "—"
                created = t["created_at"][:16].replace("T", " ")
                cat_pill = f'<span class="aos-pill">{html.escape(t["task_type"].replace("_", " ").title())}</span>'
                rows_html += (
                    f'<tr>'
                    f'<td style="font-weight:500;">{html.escape(t["title"][:42])}</td>'
                    f'<td>{cat_pill}</td>'
                    f'<td>{badge_html(t["status"])}</td>'
                    f'<td style="color:#94A3B8;">{dur}</td>'
                    f'<td style="color:#94A3B8;">{created}</td>'
                    f'</tr>'
                )
            render_html(
                '<div class="aos-card" style="padding:0.25rem 0.5rem;">'
                '<table class="aos-table">'
                '<thead><tr><th>Task</th><th>Category</th><th>Status</th><th>Duration</th><th>Created At</th></tr></thead>'
                f'<tbody>{rows_html}</tbody>'
                '</table>'
                '</div>'
            )

    with right_col:
        conn_badge = '<span style="color:#10B981;font-weight:600;">Connected</span>' if llm_status["connected"] else '<span style="color:#EF4444;font-weight:600;">Offline</span>'
        db_badge = '<span style="color:#10B981;font-weight:600;">Online</span>' if db_health.get("connected") else '<span style="color:#EF4444;font-weight:600;">Error</span>'
        active_dot = '<span style="color:#10B981;font-size:0.78rem;">● Active</span>' if llm_status["connected"] else '<span style="color:#EF4444;font-size:0.78rem;">● Offline</span>'

        render_html(
            '<div class="aos-card">'
            '<div style="font-size:1rem;font-weight:700;color:#F1F5F9;">System Overview</div>'
            '<div style="font-size:0.78rem;color:#94A3B8;margin-bottom:0.8rem;">Real-time status of your local AI stack.</div>'
            '<div class="aos-card-featured">'
            f'<div style="font-size:1.02rem;font-weight:700;color:#F1F5F9;">{html.escape(active_model)}</div>'
            '<div style="font-size:0.78rem;color:#CBD5E1;margin:0.15rem 0 0.35rem 0;">via Ollama</div>'
            f'{active_dot}'
            '</div>'
            f'<div style="display:flex;justify-content:space-between;font-size:0.82rem;padding:0.35rem 0;border-bottom:1px solid #222738;"><span style="color:#94A3B8;">Ollama Service</span>{conn_badge}</div>'
            f'<div style="display:flex;justify-content:space-between;font-size:0.82rem;padding:0.35rem 0;border-bottom:1px solid #222738;"><span style="color:#94A3B8;">SQLite Database</span>{db_badge}</div>'
            '<div style="display:flex;justify-content:space-between;font-size:0.82rem;padding:0.35rem 0;border-bottom:1px solid #222738;"><span style="color:#94A3B8;">App Services</span><span style="color:#10B981;font-weight:600;">Running</span></div>'
            '<div style="display:flex;justify-content:space-between;font-size:0.82rem;padding:0.35rem 0;"><span style="color:#94A3B8;">Agents</span><span style="color:#10B981;font-weight:600;">4 / 4 Ready</span></div>'
            '</div>'
        )

        render_html(
            '<div class="aos-card">'
            '<div style="font-size:1rem;font-weight:700;color:#F1F5F9;">Workflow Preview</div>'
            '<div style="font-size:0.78rem;color:#94A3B8;margin-bottom:0.85rem;">Multi-agent execution flow.</div>'
            '<div style="display:flex;flex-direction:column;align-items:center;">'
            '<div style="border:1px solid rgba(124,92,255,0.6);background:rgba(124,92,255,0.12);border-radius:10px;padding:0.5rem 1.4rem;font-weight:600;font-size:0.85rem;color:#F1F5F9;">◈ Supervisor</div>'
            '<div style="width:2px;height:16px;background:#334155;"></div>'
            '<div style="width:72%;height:2px;background:#334155;"></div>'
            '<div style="display:flex;justify-content:space-between;width:100%;margin-top:0.55rem;gap:0.4rem;">'
            '<div style="flex:1;text-align:center;border:1px solid rgba(56,189,248,0.45);background:rgba(56,189,248,0.08);border-radius:8px;padding:0.45rem 0.25rem;font-size:0.75rem;color:#38BDF8;font-weight:600;">Researcher</div>'
            '<div style="flex:1;text-align:center;border:1px solid rgba(16,185,129,0.45);background:rgba(16,185,129,0.08);border-radius:8px;padding:0.45rem 0.25rem;font-size:0.75rem;color:#34D399;font-weight:600;">Analyst</div>'
            '<div style="flex:1;text-align:center;border:1px solid rgba(245,158,11,0.45);background:rgba(245,158,11,0.08);border-radius:8px;padding:0.45rem 0.25rem;font-size:0.75rem;color:#FBBF24;font-weight:600;">Writer</div>'
            '</div>'
            '</div>'
            '</div>'
        )
