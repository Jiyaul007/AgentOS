"""Execution Monitor — AI Orchestration Workspace."""

import streamlit as st

from memory.repository import AgentOSRepository
from ui.components import badge_html, kpi_card, page_header, render_html


def render_execution(repo: AgentOSRepository) -> None:
    page_header(
        "MONITORING",
        "Execution Monitor",
        "Inspect live workflow stages, agent execution timeline, logs, retries, and output previews.",
    )

    tasks = repo.list_tasks(limit=50)
    if not tasks:
        st.info("No tasks recorded yet. Submit a task in **Task Console** to inspect its execution.")
        return

    task_options = {f"{t['title'][:52]} ({t['status']}) — {t['id'][:8]}": t["id"] for t in tasks}
    selected_label = st.selectbox("Select Task", list(task_options.keys()))
    task_id = task_options[selected_label]
    task = repo.get_task(task_id)
    if not task:
        return

    executions = repo.list_agent_executions(task_id=task_id)
    logs = repo.list_logs(task_id=task_id)
    current_agent = executions[-1]["agent_name"].replace(" Agent", "") if executions else "Standby"
    dur = f"{task['duration_seconds']:.2f}s" if task.get("duration_seconds") is not None else "—"

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kpi_card("Status", task["status"].replace("_", " ").title(), task["task_type"], "◉", "#38BDF8")
    with c2:
        kpi_card("Current Agent", current_agent, f"{len(executions)}/4 stages", "◈", "#7C5CFF")
    with c3:
        kpi_card("Retries", task.get("retry_count", 0), "Max 2", "↻", "#F59E0B" if task.get("retry_count", 0) else "#94A3B8")
    with c4:
        kpi_card("Duration", dur, task["id"][:8], "◷", "#10B981")

    if task.get("error_message"):
        st.error(f"Error: {task['error_message']}")

    completed_agents = sum(1 for e in executions if e["status"] == "completed")
    st.progress(min(1.0, completed_agents / 4.0), text=f"Workflow Progress: {completed_agents} / 4 stages completed")

    st.subheader("Agent Execution Timeline")
    if not executions:
        st.caption("No agent executions logged for this task yet.")
    else:
        for ex in executions:
            ex_dur = f"{ex['duration_seconds']:.2f}s" if ex.get("duration_seconds") is not None else "—"
            with st.expander(f"{ex['agent_name']} ({ex['role']}) — {ex['status'].upper()} · {ex_dur}", expanded=False):
                render_html(f'<div><strong>Status:</strong> {badge_html(ex["status"])}</div>')
                if ex.get("input_summary"):
                    st.markdown(f"**Input:** {ex['input_summary']}")
                if ex.get("output_summary"):
                    st.markdown("**Output Preview:**")
                    st.code(ex["output_summary"], language="markdown")
                if ex.get("error_message"):
                    st.error(ex["error_message"])

    st.subheader("Execution Logs")
    if not logs:
        st.caption("No logs recorded.")
    else:
        log_lines = [
            f"[{l['created_at'][:19].replace('T', ' ')}] [{l['level']}] {l.get('agent_name') or 'System'}: {l['message']}"
            for l in logs
        ]
        st.code("\n".join(log_lines), language="text")
