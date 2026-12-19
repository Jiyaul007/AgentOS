"""Settings — AI Orchestration Workspace."""

import os
import platform
import sys
import streamlit as st

from config import get_settings
from memory.database import DatabaseManager
from memory.repository import AgentOSRepository
from services.llm_service import LLMService
from ui.components import page_header


def render_settings(db: DatabaseManager, repo: AgentOSRepository) -> None:
    page_header(
        "CONFIGURATION",
        "Settings",
        "Configure local Ollama models, retry limits, memory persistence, and inspect system status.",
    )

    cfg = get_settings()
    llm_service = LLMService()
    conn_status = llm_service.check_connection()
    db_health = db.health_check()

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Ollama Connection")
        if conn_status["connected"]:
            st.success(f"Connected to {conn_status['base_url']}")
        else:
            st.error(conn_status["error"])

    with c2:
        st.subheader("Database Status")
        if db_health["connected"]:
            st.success(f"SQLite Ready: `{db_health['db_path']}`")
        else:
            st.error(db_health.get("error"))

    st.divider()
    st.subheader("Application Configuration")

    installed_models = conn_status.get("models") or []
    candidate_models = list(
        dict.fromkeys([cfg.ollama_default_model, cfg.ollama_fallback_model] + installed_models)
    )
    current_model = repo.get_setting("active_model", cfg.ollama_default_model)
    if current_model not in candidate_models:
        candidate_models.insert(0, current_model)

    selected_model = st.selectbox(
        "Active Local Model",
        candidate_models,
        index=candidate_models.index(current_model),
    )

    current_retries = int(repo.get_setting("max_retries", str(cfg.max_retries)) or "2")
    max_retries = st.slider("Maximum Retries per Agent", min_value=0, max_value=5, value=current_retries)

    current_mem = (repo.get_setting("memory_enabled", "true") or "true").lower() == "true"
    memory_enabled = st.toggle("Enable Automatic Long-Term Memory Persistence", value=current_mem)

    if st.button("Save Settings", type="primary"):
        repo.set_setting("active_model", selected_model)
        repo.set_setting("max_retries", str(max_retries))
        repo.set_setting("memory_enabled", "true" if memory_enabled else "false")
        LLMService.reset_shared_instance()
        st.success("Settings saved.")

    st.divider()
    st.subheader("System Information")
    st.json(
        {
            "os": f"{platform.system()} {platform.release()}",
            "python_version": sys.version.split()[0],
            "cpu_count": os.cpu_count(),
            "ollama_base_url": cfg.ollama_base_url,
            "default_model": cfg.ollama_default_model,
            "fallback_model": cfg.ollama_fallback_model,
            "max_file_size_mb": cfg.max_file_size_mb,
        }
    )
