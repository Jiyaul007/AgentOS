"""Tests for individual AgentOS agents using mocked LLM responses."""

from pathlib import Path
from agents.analyst import run_analyst
from agents.researcher import run_researcher
from agents.supervisor import run_supervisor
from agents.writer import run_writer
from tests.conftest import MockAgentLLM


def test_supervisor_json_and_fallback():
    llm = MockAgentLLM(
        responses=[
            '{"task_type": "calculation", "plan": ["Parse numbers", "Calculate", "Explain"], "needs_research": true, "needs_analysis": true, "needs_writer": true, "math_expression": "10 + 20"}'
        ]
    )
    res = run_supervisor(llm, "Calculate 10 + 20")
    assert res["task_type"] == "calculation"
    assert res["math_expression"] == "10 + 20"
    assert res["used_fallback"] is False

    bad_llm = MockAgentLLM(responses=["Not valid JSON at all"])
    res_fb = run_supervisor(bad_llm, "Calculate the total of 5, 10, 15")
    assert res_fb["used_fallback"] is True
    assert res_fb["task_type"] == "calculation"
    assert res_fb["math_expression"] == "5 + 10 + 15"


def test_researcher_analyst_writer_pipeline(tmp_path: Path):
    doc = tmp_path / "spec.md"
    doc.write_text("# Spec\nFeature A: SQLite storage.\nMissing: Backup schedule.", encoding="utf-8")

    llm = MockAgentLLM(
        responses=[
            "Fact: Feature A is SQLite storage (spec.md).",
            "**Verified Facts:** SQLite storage.\n**Gaps & Missing Information:** Backup schedule.",
            "# Project Report\n## Executive Summary\nSQLite storage is defined; backup schedule is missing.",
        ]
    )

    r = run_researcher(llm, "Analyze spec", document_path=str(doc))
    assert r["ok"] is True
    assert "SQLite" in r["summary"]

    a = run_analyst(llm, "Analyze spec", r["summary"])
    assert a["ok"] is True
    assert "Gaps" in a["analysis"]

    w = run_writer(llm, "Analyze spec", r["summary"], a["analysis"])
    assert w["ok"] is True
    assert "# Project Report" in w["report"]
