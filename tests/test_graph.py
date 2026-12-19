"""Tests for LangGraph workflow execution, conditional routing, and retry limits."""

from pathlib import Path
from services.execution_service import ExecutionService
from services.task_service import TaskService
from tests.conftest import MockAgentLLM


def test_full_graph_execution_and_memory_persistence(temp_db, tmp_path: Path):
    _, repo = temp_db
    task_svc = TaskService(repo)
    ckpt_db = str(tmp_path / "ckpt.db")
    exec_svc = ExecutionService(repo, checkpoint_db_path=ckpt_db)

    task = task_svc.create_task("Calculate 100 + 250 and explain.")
    llm = MockAgentLLM(
        responses=[
            '{"task_type": "calculation", "plan": ["Calc", "Analyze", "Write"], "needs_research": true, "needs_analysis": true, "needs_writer": true, "math_expression": "100 + 250"}',
            "Calculator returned 350.",
            "Verified Fact: 100 + 250 = 350.",
            "# Calculation Report\nThe total of 100 + 250 is **350**.",
        ]
    )

    outcome = exec_svc.execute_task(task["id"], llm=llm)
    assert outcome["status"] == "completed"

    saved_task = repo.get_task(task["id"])
    assert saved_task["status"] == "completed"
    assert "350" in saved_task["final_output"]

    memories = repo.list_memories()
    assert len(memories) == 1
    executions = repo.list_agent_executions(task_id=task["id"])
    assert len(executions) == 4


def test_retry_limit_enforcement_on_agent_failure(temp_db, tmp_path: Path):
    _, repo = temp_db
    repo.set_setting("max_retries", "2")
    task_svc = TaskService(repo)
    exec_svc = ExecutionService(repo, checkpoint_db_path=str(tmp_path / "ckpt.db"))

    task = task_svc.create_task("Trigger failure in research")
    # Call 1 = Supervisor succeeds, Calls 2,3,4 = Research fails repeatedly
    llm = MockAgentLLM(
        responses=['{"task_type": "general", "plan": ["R", "A", "W"]}'],
        fail_on_calls=[2, 3, 4, 5],
    )

    outcome = exec_svc.execute_task(task["id"], llm=llm)
    assert outcome["status"] == "failed"

    saved_task = repo.get_task(task["id"])
    assert saved_task["status"] == "failed"
    assert saved_task["retry_count"] == 3  # initial attempt + 2 retries -> stops
