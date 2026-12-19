"""AgentOS — AI Orchestration Workspace (Streamlit Entry Point)."""

from pathlib import Path
import sys
import streamlit as st

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from human_approval.approval_service import ApprovalService
from memory.database import DatabaseManager
from memory.repository import AgentOSRepository
from services.execution_service import ExecutionService
from services.llm_service import LLMService
from services.task_service import TaskService
from ui.agents import render_agents
from ui.approvals import render_approvals
from ui.components import render_html
from ui.execution import render_execution
from ui.history import render_history
from ui.memory import render_memory
from ui.overview import render_overview
from ui.settings import render_settings
from ui.task_console import render_task_console


st.set_page_config(
    page_title="AgentOS — AI Orchestration Workspace",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _load_css() -> None:
    css_path = APP_DIR / "assets" / "styles.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


@st.cache_resource
def _init_backend():
    db = DatabaseManager()
    db.initialize()
    repo = AgentOSRepository(db)
    task_service = TaskService(repo)
    execution_service = ExecutionService(repo)
    approval_service = ApprovalService(repo)
    return db, repo, task_service, execution_service, approval_service


def main() -> None:
    _load_css()
    db, repo, task_service, execution_service, approval_service = _init_backend()

    with st.sidebar:
        render_html(
            '<div style="display:flex;align-items:center;gap:0.65rem;padding:0.25rem 0 0.9rem 0;border-bottom:1px solid #222738;margin-bottom:0.85rem;">'
            '<div style="width:34px;height:34px;border-radius:8px;background:linear-gradient(135deg,#7C5CFF,#38BDF8);display:flex;align-items:center;justify-content:center;font-weight:800;color:#fff;font-size:1rem;">A</div>'
            '<div>'
            '<div style="font-weight:700;font-size:1rem;color:#F1F5F9;line-height:1.1;">AgentOS</div>'
            '<div style="font-size:0.72rem;color:#94A3B8;">AI Orchestration Workspace</div>'
            '</div>'
            '</div>'
        )

        pending_count = len(approval_service.list_pending())
        pages = [
            "Overview",
            "Task Console",
            "Agent Workspace",
            "Execution Monitor",
            "Memory Center",
            f"Approval Center ({pending_count})" if pending_count else "Approval Center",
            "Task History",
            "Settings",
        ]
        selected = st.radio("Navigation", pages, label_visibility="collapsed")

        st.divider()
        llm_status = LLMService().check_connection(timeout=1.5)
        db_ok = db.health_check().get("connected", False)
        active_model = repo.get_setting("active_model", "qwen2.5:1.5b") or "qwen2.5:1.5b"
        ollama_dot = "#10B981" if llm_status["connected"] else "#EF4444"
        ollama_txt = "Connected" if llm_status["connected"] else "Offline"
        db_txt = "SQLite (Online)" if db_ok else "Error"
        health_txt = "Healthy" if (llm_status["connected"] and db_ok) else "Degraded"

        render_html(
            '<div class="aos-card" style="padding:0.8rem 0.9rem;">'
            '<div style="font-size:0.78rem;font-weight:600;color:#F1F5F9;margin-bottom:0.5rem;">System Status</div>'
            f'<div style="display:flex;justify-content:space-between;font-size:0.76rem;margin-bottom:0.3rem;"><span style="color:#94A3B8;">Ollama</span><span style="color:{ollama_dot};font-weight:600;">● {ollama_txt}</span></div>'
            f'<div style="display:flex;justify-content:space-between;font-size:0.76rem;margin-bottom:0.3rem;"><span style="color:#94A3B8;">Model</span><span style="color:#F1F5F9;">{active_model}</span></div>'
            f'<div style="display:flex;justify-content:space-between;font-size:0.76rem;margin-bottom:0.3rem;"><span style="color:#94A3B8;">Database</span><span style="color:#10B981;">{db_txt}</span></div>'
            f'<div style="display:flex;justify-content:space-between;font-size:0.76rem;"><span style="color:#94A3B8;">Health</span><span style="color:{ollama_dot};">● {health_txt}</span></div>'
            '</div>'
        )

    if selected == "Overview":
        render_overview(db, repo)
    elif selected == "Task Console":
        render_task_console(repo, task_service, execution_service)
    elif selected == "Agent Workspace":
        render_agents(repo)
    elif selected == "Execution Monitor":
        render_execution(repo)
    elif selected == "Memory Center":
        render_memory(repo)
    elif selected.startswith("Approval Center"):
        render_approvals(approval_service, execution_service)
    elif selected == "Task History":
        render_history(task_service)
    elif selected == "Settings":
        render_settings(db, repo)


if __name__ == "__main__":
    main()
