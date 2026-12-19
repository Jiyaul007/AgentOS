"""Research Agent: reads documents, runs safe tools, and extracts factual findings."""

from typing import Any, Optional
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

from tools.calculator import calculate
from tools.document_search import search_text
from tools.file_reader import read_document


RESEARCH_SYSTEM_PROMPT = """You are the Research Agent in AgentOS.
Your job is to extract key facts, figures, features, and references from the provided source material.
Rules:
1. Only state facts present in the provided documents, tool outputs, or saved memories.
2. Never invent information that is missing from the sources.
3. Cite document filenames or tool outputs where available.
4. Keep your response concise, structured, and factual."""


def run_researcher(
    llm: BaseChatModel,
    user_instruction: str,
    document_path: Optional[str] = None,
    math_expression: Optional[str] = None,
    memories: Optional[list[dict[str, Any]]] = None,
) -> dict[str, Any]:
    """Gather facts from documents, calculator tool, and saved memories."""
    tool_logs: list[str] = []
    evidence_blocks: list[str] = []

    if document_path:
        doc = read_document(document_path)
        if not doc["ok"]:
            return {
                "ok": False,
                "summary": "",
                "tool_logs": [f"read_document failed: {doc['error']}"],
                "error": doc["error"],
            }
        tool_logs.append(
            f"read_document: Read '{doc['filename']}' ({doc['char_count']} chars, truncated={doc['truncated']})."
        )
        search_res = search_text(doc["content"], user_instruction, max_matches=5)
        snippet_lines = [
            f"- Line {m['line']}: {m['snippet']}" for m in search_res.get("matches", [])
        ]
        evidence_blocks.append(
            f"=== DOCUMENT: {doc['filename']} ===\n{doc['content']}\n\n"
            + (
                "=== KEYWORD MATCHES ===\n" + "\n".join(snippet_lines)
                if snippet_lines
                else ""
            )
        )

    if math_expression:
        calc_res = calculate(str(math_expression))
        if calc_res["ok"]:
            tool_logs.append(
                f"calculator: {calc_res['expression']} = {calc_res['result']}"
            )
            evidence_blocks.append(
                f"=== CALCULATOR RESULT ===\nExpression: {calc_res['expression']}\nResult: {calc_res['result']}"
            )
        else:
            tool_logs.append(f"calculator error: {calc_res['error']}")
            evidence_blocks.append(
                f"=== CALCULATOR ERROR ===\nExpression: {calc_res['expression']}\nError: {calc_res['error']}"
            )

    if memories:
        mem_lines = [
            f"- [{m.get('category', 'summary')}] ({m.get('created_at', '')[:10]}): {m.get('content', '')}"
            for m in memories[:10]
        ]
        tool_logs.append(f"memory_lookup: Loaded {len(mem_lines)} saved memory record(s).")
        evidence_blocks.append("=== SAVED MEMORIES ===\n" + "\n".join(mem_lines))

    if not evidence_blocks:
        evidence_blocks.append(
            "No external document or saved memory was attached. Rely strictly on the user instruction."
        )

    combined_evidence = "\n\n".join(evidence_blocks)
    messages = [
        SystemMessage(content=RESEARCH_SYSTEM_PROMPT),
        HumanMessage(
            content=(
                f"User Instruction: {user_instruction}\n\n"
                f"Source Evidence:\n{combined_evidence[:9000]}"
            )
        ),
    ]
    response = llm.invoke(messages)
    summary = str(getattr(response, "content", response)).strip()
    if not summary:
        return {
            "ok": False,
            "summary": "",
            "tool_logs": tool_logs,
            "error": "Research Agent received an empty response from the model.",
        }

    return {
        "ok": True,
        "summary": summary,
        "tool_logs": tool_logs,
        "error": None,
    }
