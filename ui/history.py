"""Task History — AI Orchestration Workspace."""

import streamlit as st

from services.task_service import TaskService
from ui.components import page_header


def render_history(task_service: TaskService) -> None:
    page_header(
        "ARCHIVE",
        "Task History",
        "Browse completed, failed, and paused tasks, inspect full outputs, or delete history.",
    )

    status_filter = st.selectbox(
        "Filter by Status",
        ["all", "completed", "waiting_approval", "running", "failed", "rejected", "pending"],
    )
    tasks = task_service.list_tasks(
        limit=100, status=None if status_filter == "all" else status_filter
    )

    if not tasks:
        st.info("No tasks match the selected filter.")
        return

    for t in tasks:
        dur = f"{t['duration_seconds']:.2f}s" if t.get("duration_seconds") is not None else "—"
        header = f"{t['title'][:60]} | {t['status'].upper()} | {dur} | {t['created_at'][:16].replace('T', ' ')}"
        with st.expander(header, expanded=False):
            st.markdown(f"**Task ID:** `{t['id']}`")
            st.markdown(f"**Instruction:** {t['user_instruction']}")
            if t.get("error_message"):
                st.error(t["error_message"])
            if t.get("final_output"):
                st.markdown("**Final Output:**")
                st.markdown(t["final_output"])
            if t.get("output_file_path"):
                st.caption(f"Output File: `{t['output_file_path']}`")

            if st.button("Delete Task History", key=f"del_task_{t['id']}"):
                task_service.delete_task(t["id"])
                st.rerun()
