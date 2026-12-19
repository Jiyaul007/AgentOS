"""Writer Agent: generates clean, structured Markdown reports from agent outputs."""

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage


WRITER_SYSTEM_PROMPT = """You are the Writer Agent in AgentOS.
Produce a polished, professional Markdown report using ONLY the provided research and analysis outputs.
Rules:
1. Organize content with clear Markdown headings (Executive Summary, Key Findings, Analysis & Gaps, Recommendations / Conclusion).
2. Preserve factual accuracy from the Research and Analysis outputs.
3. Do not fabricate metrics, citations, or facts not present in the inputs.
4. Return clean Markdown."""


def run_writer(
    llm: BaseChatModel,
    user_instruction: str,
    research_results: str,
    analysis_results: str,
) -> dict:
    """Synthesize research and analysis into a structured Markdown report."""
    messages = [
        SystemMessage(content=WRITER_SYSTEM_PROMPT),
        HumanMessage(
            content=(
                f"User Instruction: {user_instruction}\n\n"
                f"Research Findings:\n{research_results[:5000]}\n\n"
                f"Analysis:\n{analysis_results[:5000]}"
            )
        ),
    ]
    response = llm.invoke(messages)
    report = str(getattr(response, "content", response)).strip()
    if not report:
        return {
            "ok": False,
            "report": "",
            "error": "Writer Agent received an empty response from the model.",
        }
    return {"ok": True, "report": report, "error": None}
