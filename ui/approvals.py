"""Approval Center — AI Orchestration Workspace."""

import html
import streamlit as st

from human_approval.approval_service import ApprovalService
from services.execution_service import ExecutionService
from ui.components import badge_html, page_header, render_html


def render_approvals(
    approval_service: ApprovalService,
    execution_service: ExecutionService,
) -> None:
    page_header(
        "GOVERNANCE",
        "Approval Center",
        "Review pending consequential actions, approve execution, or reject with a reason.",
    )

    pending = approval_service.list_pending()
    st.subheader(f"Pending Approvals ({len(pending)})")

    if not pending:
        st.success("No pending approvals right now.")
    else:
        for item in pending:
            render_html(
                f'<div class="aos-card" style="border-color:rgba(245,158,11,0.45);">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.45rem;">'
                f'<span style="font-weight:700;color:#F1F5F9;">{html.escape(item["action_type"].replace("_", " ").title())} · {html.escape(item["agent_name"])}</span>'
                f'{badge_html("waiting_approval", "Pending")}'
                f'</div>'
                f'<div style="font-size:0.88rem;color:#CBD5E1;margin-bottom:0.4rem;">{html.escape(item["explanation"])}</div>'
                f'<div style="font-size:0.76rem;color:#94A3B8;">Target: {html.escape(item.get("target_resource") or "N/A")} · Task: {item["task_id"][:8]}</div>'
                f'</div>'
            )
            reason = st.text_input(
                "Optional Rejection Reason",
                key=f"rej_reason_{item['id']}",
                placeholder="Explain why if rejecting...",
            )
            c1, c2, _ = st.columns([1, 1, 4])
            with c1:
                if st.button("Approve", key=f"approve_{item['id']}", type="primary", use_container_width=True):
                    with st.spinner("Resuming workflow..."):
                        execution_service.resume_after_approval(item["id"], approved=True)
                    st.success("Approved and resumed.")
                    st.rerun()
            with c2:
                if st.button("Reject", key=f"reject_{item['id']}", use_container_width=True):
                    with st.spinner("Recording rejection..."):
                        execution_service.resume_after_approval(
                            item["id"],
                            approved=False,
                            rejection_reason=reason or "Rejected by user.",
                        )
                    st.warning("Action rejected.")
                    st.rerun()

    st.divider()
    st.subheader("Approval History")
    history = approval_service.list_history(limit=50)
    if not history:
        st.caption("No past approval decisions recorded.")
    else:
        for h in history:
            status = h["status"]
            decided = (h.get("decided_at") or "")[:16].replace("T", " ")
            reason_html = (
                f'<div style="font-size:0.78rem;color:#F87171;margin-top:0.25rem;">Reason: {html.escape(h["rejection_reason"])}</div>'
                if h.get("rejection_reason")
                else ""
            )
            render_html(
                f'<div class="aos-card">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;">'
                f'<span style="font-weight:600;color:#F1F5F9;">{html.escape(h["action_type"].replace("_", " ").title())} · {html.escape(h["agent_name"])}</span>'
                f'{badge_html(status)}'
                f'</div>'
                f'<div style="font-size:0.76rem;color:#94A3B8;margin-top:0.25rem;">Target: {html.escape(h.get("target_resource") or "N/A")} · Decided: {decided}</div>'
                f'{reason_html}'
                f'</div>'
            )
