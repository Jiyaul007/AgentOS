"""Shared pytest fixtures for AgentOS tests."""

from pathlib import Path
import sys
from typing import Any, List, Optional

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
import pytest

AGENTOS_ROOT = Path(__file__).resolve().parents[1]
if str(AGENTOS_ROOT) not in sys.path:
    sys.path.insert(0, str(AGENTOS_ROOT))

from memory.database import DatabaseManager
from memory.repository import AgentOSRepository


class MockAgentLLM(BaseChatModel):
    """Deterministic mock ChatModel for offline unit and workflow tests."""

    responses: List[str] = []
    call_count: int = 0
    fail_on_calls: List[int] = []

    @property
    def _llm_type(self) -> str:
        return "mock-agent-llm"

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[Any] = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.call_count += 1
        if self.call_count in self.fail_on_calls:
            raise RuntimeError(f"Simulated LLM failure on call {self.call_count}")
        idx = min(self.call_count - 1, len(self.responses) - 1) if self.responses else -1
        text = self.responses[idx] if idx >= 0 else "Mock response"
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=text))])


@pytest.fixture()
def temp_db(tmp_path: Path) -> tuple[DatabaseManager, AgentOSRepository]:
    db_file = tmp_path / "test_agentos.db"
    db = DatabaseManager(db_path=db_file)
    db.initialize()
    repo = AgentOSRepository(db)
    return db, repo
