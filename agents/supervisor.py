"""Supervisor Agent: classifies tasks, builds execution plans, and consolidates results."""

import json
import re
from typing import Any
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage


SUPERVISOR_SYSTEM_PROMPT = """You are the Supervisor Agent in AgentOS.
Analyze the user's instruction and respond ONLY with valid JSON containing:
{
  "task_type": "document_analysis | calculation | memory_summary | report_generation | general",
  "plan": ["step 1", "step 2", "step 3"],
  "needs_research": true,
  "needs_analysis": true,
  "needs_writer": true,
  "math_expression": null
}
If the user asks to calculate numbers, put a valid Python arithmetic expression in "math_expression" (e.g., "12 + 45 + 88" or "sum(10, 20, 30)"), otherwise null.
Keep the plan to 3 to 5 concise steps."""


def _extract_json(text: str) -> dict[str, Any]:
    """Extract a JSON object from LLM output, handling markdown fences."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(0)
    return json.loads(cleaned)


def _heuristic_plan(instruction: str, has_document: bool) -> dict[str, Any]:
    """Deterministic fallback plan if a small local model returns invalid JSON."""
    lower = instruction.lower()
    if any(k in lower for k in ("calculate", "sum", "total", "average", "multiply", "divide")):
        nums = re.findall(r"-?\d+(?:\.\d+)?", instruction)
        expr = " + ".join(nums) if len(nums) >= 2 else None
        return {
            "task_type": "calculation",
            "plan": [
                "Extract numbers and expression from instruction",
                "Execute safe calculator tool",
                "Explain calculation and final result",
            ],
            "needs_research": True,
            "needs_analysis": True,
            "needs_writer": True,
            "math_expression": expr,
        }
    if "memory" in lower or "previous" in lower:
        return {
            "task_type": "memory_summary",
            "plan": [
                "Retrieve saved memories from persistent storage",
                "Analyze past task summaries and patterns",
                "Generate structured summary report",
            ],
            "needs_research": True,
            "needs_analysis": True,
            "needs_writer": True,
            "math_expression": None,
        }
    task_type = "document_analysis" if has_document else "report_generation"
    return {
        "task_type": task_type,
        "plan": [
            "Gather relevant context and read supplied documents",
            "Analyze findings, patterns, and missing requirements",
            "Write a structured Markdown report",
        ],
        "needs_research": True,
        "needs_analysis": True,
        "needs_writer": True,
        "math_expression": None,
    }


def run_supervisor(
    llm: BaseChatModel,
    user_instruction: str,
    has_document: bool = False,
) -> dict[str, Any]:
    """Analyze the instruction and return a structured execution plan."""
    if not user_instruction or not user_instruction.strip():
        raise ValueError("User instruction cannot be empty.")

    context_note = "A document was provided." if has_document else "No document was provided."
    messages = [
        SystemMessage(content=SUPERVISOR_SYSTEM_PROMPT),
        HumanMessage(content=f"Instruction: {user_instruction.strip()}\nContext: {context_note}"),
    ]
    try:
        response = llm.invoke(messages)
        raw_text = str(getattr(response, "content", response))
        parsed = _extract_json(raw_text)
        plan = parsed.get("plan")
        if not isinstance(plan, list) or not plan:
            raise ValueError("Missing plan list")
        return {
            "task_type": str(parsed.get("task_type") or "general"),
            "plan": [str(s) for s in plan[:6]],
            "needs_research": bool(parsed.get("needs_research", True)),
            "needs_analysis": bool(parsed.get("needs_analysis", True)),
            "needs_writer": bool(parsed.get("needs_writer", True)),
            "math_expression": parsed.get("math_expression"),
            "used_fallback": False,
        }
    except Exception:
        fallback = _heuristic_plan(user_instruction, has_document)
        fallback["used_fallback"] = True
        return fallback
