"""Reusable UI helpers for AgentOS (zero-indented HTML to avoid Streamlit Markdown code blocks)."""

from datetime import datetime
import html
from typing import Any
import streamlit as st


def render_html(markup: str) -> None:
    """Render HTML cleanly without leading 4-space indentation that triggers Markdown code blocks."""
    cleaned = "\n".join(line.lstrip() for line in markup.splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


def greeting_by_hour() -> str:
    hour = datetime.now().hour
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


def page_header(eyebrow: str, title: str, subtitle: str) -> None:
    render_html(
        f'<div class="aos-page-header">'
        f'<div class="aos-page-eyebrow">{html.escape(eyebrow)}</div>'
        f'<h1 class="aos-page-title">{html.escape(title)}</h1>'
        f'<p class="aos-page-sub">{html.escape(subtitle)}</p>'
        f'</div>'
    )


def badge_html(status: str, label: str | None = None) -> str:
    safe = html.escape(status.lower())
    text = html.escape(label or status.replace("_", " ").title())
    return f'<span class="aos-badge aos-badge-{safe}">{text}</span>'


def kpi_card(label: str, value: Any, sub: str = "", icon: str = "◈", sub_color: str = "#10B981") -> None:
    sub_html = f'<span class="aos-kpi-sub" style="color:{sub_color};">{html.escape(sub)}</span>' if sub else ""
    render_html(
        f'<div class="aos-card">'
        f'<div style="display:flex;align-items:center;gap:0.45rem;">'
        f'<span style="color:#7C5CFF;font-size:1rem;">{icon}</span>'
        f'<span class="aos-kpi-label">{html.escape(label)}</span>'
        f'</div>'
        f'<div style="display:flex;justify-content:space-between;align-items:baseline;margin-top:0.4rem;">'
        f'<span class="aos-kpi-value">{html.escape(str(value))}</span>'
        f'{sub_html}'
        f'</div>'
        f'</div>'
    )
