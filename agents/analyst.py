"""Analysis Agent: identifies patterns, comparisons, and missing requirements."""

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage


ANALYSIS_SYSTEM_PROMPT = """You are the Analysis Agent in AgentOS.
Analyze the Research Agent's output against the user's instruction.
Rules:
1. Identify key patterns, strengths, and insights.
2. Identify missing information, gaps, or unanswered requirements.
3. Clearly separate:
   - **Verified Facts** (directly supported by research output)
   - **Gaps & Missing Information** (what is absent or unclear)
   - **Assumptions / Recommendations** (inferred next steps, clearly labeled as assumptions)
4. Be concise and objective."""


def run_analyst(
    llm: BaseChatModel,
    user_instruction: str,
    research_results: str,
    task_type: str = "general",
) -> dict:
    """Produce structured analysis distinguishing verified facts from assumptions and gaps."""
    if not research_results or not research_results.strip():
        return {
            "ok": False,
            "analysis": "",
            "error": "Cannot run Analysis Agent without research results.",
        }

    messages = [
        SystemMessage(content=ANALYSIS_SYSTEM_PROMPT),
        HumanMessage(
            content=(
                f"Task Type: {task_type}\n"
                f"User Instruction: {user_instruction}\n\n"
                f"Research Output:\n{research_results[:8000]}"
            )
        ),
    ]
    response = llm.invoke(messages)
    analysis = str(getattr(response, "content", response)).strip()
    if not analysis:
        return {
            "ok": False,
            "analysis": "",
            "error": "Analysis Agent received an empty response from the model.",
        }
    return {"ok": True, "analysis": analysis, "error": None}
