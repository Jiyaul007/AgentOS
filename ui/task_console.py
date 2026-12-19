"""Task Console — AI Orchestration Workspace."""

import html
import streamlit as st

from memory.repository import AgentOSRepository
from services.execution_service import ExecutionService
from services.task_service import TaskService
from ui.components import badge_html, page_header, render_html


DEMO_PROMPTS = {
    "Demo 1: Explain Document": "Explain the contents of this project document and summarize its key points.",
    "Demo 2: Calculate & Explain": "Calculate the total of 1250, 3400, 875, and 450, and explain the result.",
    "Demo 3: Requirements Report": "Analyze the project requirements and generate a structured professional report.",
    "Demo 4: Find Missing Info": "Find missing information and gaps in my project documentation.",
    "Demo 5: Summarize Memory": "Summarize my previous project tasks using saved memory.",
    "Demo 6: Overwrite Approval": "Generate a project status report and save it to report.md (request approval if it already exists).",
}


def render_task_console(
    repo: AgentOSRepository,
    task_service: TaskService,
    execution_service: ExecutionService,
) -> None:
    page_header(
        "TASK CONSOLE",
        "Submit natural-language tasks, attach source documents, and run your multi-agent workforce.",
        "Task Console",
    )

    if "console_instruction" not in st.session_state:
        st.session_state["console_instruction"] = ""

    st.caption("Quick Demonstration Tasks")
    demo_cols = st.columns(3)
    for idx, (label, prompt_text) in enumerate(DEMO_PROMPTS.items()):
        with demo_cols[idx % 3]:
            if st.button(label, key=f"demo_btn_{idx}", use_container_width=True):
                st.session_state["console_instruction"] = prompt_text
                if "report.md" in prompt_text:
                    st.session_state["console_output_file"] = "report.md"

    instruction = st.text_area(
        "Task Instruction",
        key="console_instruction",
        height=130,
        placeholder="e.g., Analyze my project documentation, identify its main features, find missing requirements, and prepare a professional project report.",
    )

    col1, col2, col3 = st.columns(3)
    with col1:
        task_category = st.selectbox(
            "Task Category",
            ["auto-detect", "document_analysis", "calculation", "memory_summary", "report_generation"],
        )
    with col2:
        execution_mode = st.selectbox(
            "Execution Mode",
            ["standard", "require_approval"],
            help="'require_approval' pauses in Approval Center before finalizing.",
        )
    with col3:
        output_filename = st.text_input(
            "Optional Output File (in outputs/)",
            key="console_output_file",
            placeholder="e.g., project_report.md",
        )

    uploaded_file = st.file_uploader(
        "Optional Document Upload (TXT, Markdown, PDF — max 5 MB)",
        type=["txt", "md", "markdown", "pdf"],
    )

    if st.button("Run Multi-Agent Task", type="primary"):
        if not instruction or not instruction.strip():
            st.error("Please enter a task instruction before submitting.")
            return

        doc_path = None
        if uploaded_file is not None:
            try:
                doc_path = task_service.save_uploaded_document(
                    uploaded_file.name, uploaded_file.getvalue()
                )
            except ValueError as exc:
                st.error(f"Document upload error: {exc}")
                return

        try:
            task = task_service.create_task(
                user_instruction=instruction,
                execution_mode=execution_mode,
                document_path=doc_path,
                output_filename=output_filename or None,
            )
            if task_category != "auto-detect":
                repo.update_task(task["id"], task_type=task_category)

            st.session_state["last_task_id"] = task["id"]
            with st.spinner("Running Supervisor → Researcher → Analyst → Writer..."):
                outcome = execution_service.execute_task(task["id"])
            st.session_state["last_outcome"] = outcome
        except Exception as exc:
            st.error(f"Failed to execute task: {exc}")
            return

    last_task_id = st.session_state.get("last_task_id")
    if last_task_id:
        task_data = repo.get_task(last_task_id)
        if task_data:
            st.divider()
            status = task_data["status"]
            dur = f"{task_data['duration_seconds']:.2f}s" if task_data.get("duration_seconds") is not None else "—"
            render_html(
                f'<div class="aos-card">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;">'
                f'<span style="font-size:0.88rem;color:#94A3B8;">Task <strong style="color:#F1F5F9;">{task_data["id"][:12]}</strong> · {html.escape(task_data["task_type"])} · {dur}</span>'
                f'{badge_html(status)}'
                f'</div>'
                f'</div>'
            )
            if status == "waiting_approval":
                st.warning("Workflow paused for human approval. Open **Approval Center** to approve or reject.")
            elif status in ("failed", "rejected"):
                st.error(task_data.get("error_message") or "Task did not complete.")
            if task_data.get("final_output"):
                st.markdown(task_data["final_output"])
            if task_data.get("output_file_path"):
                st.caption(f"Saved output file: `{task_data['output_file_path']}`")
