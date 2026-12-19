"""Tests for human-in-the-loop approval pause/resume and rejection safety."""

from pathlib import Path
from config import get_settings
from services.execution_service import ExecutionService
from services.task_service import TaskService
from tests.conftest import MockAgentLLM


def test_approval_pause_approve_and_reject(temp_db, tmp_path: Path, monkeypatch):
    _, repo = temp_db
    out_dir = tmp_path / "outputs"
    out_dir.mkdir()
    monkeypatch.setenv("AGENTOS_OUTPUT_DIR", str(out_dir))

    existing = out_dir / "demo_report.md"
    existing.write_text("# Old Content", encoding="utf-8")

    task_svc = TaskService(repo)
    ckpt_db = str(tmp_path / "ckpt.db")
    exec_svc = ExecutionService(repo, checkpoint_db_path=ckpt_db)

    # 1. Test Rejection: existing file must NOT be overwritten
    task1 = task_svc.create_task("Generate report", output_filename="demo_report.md")
    llm1 = MockAgentLLM(
        responses=[
            '{"task_type": "report_generation", "plan": ["R", "A", "W"]}',
            "Research facts.",
            "Analysis facts.",
            "# New Rejected Content",
        ]
    )
    res1 = exec_svc.execute_task(task1["id"], llm=llm1)
    assert res1["status"] == "waiting_approval"

    pending = exec_svc.approval_service.list_pending()
    assert len(pending) == 1
    approval_id = pending[0]["id"]

    resumed_rej = exec_svc.resume_after_approval(
        approval_id, approved=False, rejection_reason="Keep old file", llm=llm1
    )
    assert resumed_rej["status"] == "rejected"
    assert existing.read_text(encoding="utf-8") == "# Old Content"

    # 2. Test Approval: existing file SHOULD be overwritten
    task2 = task_svc.create_task("Generate report", output_filename="demo_report.md")
    llm2 = MockAgentLLM(
        responses=[
            '{"task_type": "report_generation", "plan": ["R", "A", "W"]}',
            "Research facts.",
            "Analysis facts.",
            "# New Approved Content",
        ]
    )
    res2 = exec_svc.execute_task(task2["id"], llm=llm2)
    assert res2["status"] == "waiting_approval"

    pending2 = exec_svc.approval_service.list_pending()
    assert len(pending2) == 1
    resumed_ok = exec_svc.resume_after_approval(pending2[0]["id"], approved=True, llm=llm2)
    assert resumed_ok["status"] == "completed"
    assert existing.read_text(encoding="utf-8") == "# New Approved Content"
