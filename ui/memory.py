"""Memory Center — AI Orchestration Workspace."""

import html
import streamlit as st

from memory.repository import AgentOSRepository
from ui.components import page_header, render_html


def render_memory(repo: AgentOSRepository) -> None:
    page_header(
        "MEMORY",
        "Memory Center",
        "Search, inspect, add, and delete persistent SQLite long-term memories.",
    )

    with st.expander("Add Project Context or Preference", expanded=False):
        cat = st.selectbox("Category", ["project_context", "fact", "preference", "summary"])
        content = st.text_area("Memory Content", placeholder="e.g., Target deployment OS is Windows 11 with 8 GB RAM.")
        if st.button("Save Memory", type="primary"):
            if content.strip():
                repo.add_memory(content=content.strip(), category=cat, approved_by_user=True)
                st.success("Memory saved.")
                st.rerun()
            else:
                st.warning("Memory content cannot be empty.")

    c1, c2 = st.columns([3, 1])
    with c1:
        search_q = st.text_input("Search memories", placeholder="Type keywords...")
    with c2:
        cat_filter = st.selectbox("Category", ["all", "summary", "project_context", "fact", "preference"])

    memories = repo.list_memories(search_query=search_q, category=cat_filter, limit=100)
    if not memories:
        st.info("No matching memories stored.")
        return

    for mem in memories:
        col_a, col_b = st.columns([5, 1])
        task_ref = mem["task_id"][:8] if mem.get("task_id") else "Manual"
        ts = mem["created_at"][:16].replace("T", " ")
        with col_a:
            render_html(
                f'<div class="aos-card">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.45rem;">'
                f'<span class="aos-pill">{html.escape(mem["category"])}</span>'
                f'<span style="font-size:0.75rem;color:#94A3B8;">#{mem["id"]} · Task: {task_ref} · {ts}</span>'
                f'</div>'
                f'<div style="font-size:0.88rem;color:#E2E8F0;">{html.escape(mem["content"])}</div>'
                f'</div>'
            )
        with col_b:
            if st.button("Delete", key=f"del_mem_{mem['id']}", use_container_width=True):
                repo.delete_memory(mem["id"])
                st.rerun()
