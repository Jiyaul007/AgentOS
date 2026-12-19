"""Task management service for AgentOS."""

from pathlib import Path
import re
from typing import Any, Optional

from config import BASE_DIR, get_settings
from memory.repository import AgentOSRepository
from tools.file_reader import ALLOWED_READ_EXTENSIONS


UPLOAD_DIR = BASE_DIR / "uploads"


class TaskService:
    """Handles task creation, uploaded document staging, and task history queries."""

    def __init__(self, repo: AgentOSRepository) -> None:
        self.repo = repo
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    def save_uploaded_document(self, filename: str, raw_bytes: bytes) -> str:
        """Validate and store an uploaded document safely on disk."""
        settings = get_settings()
        max_bytes = settings.max_file_size_mb * 1024 * 1024

        clean_name = Path(filename).name
        clean_name = re.sub(r"[^A-Za-z0-9._-]", "_", clean_name)
        if not clean_name:
            raise ValueError("Invalid uploaded filename.")

        ext = Path(clean_name).suffix.lower()
        if ext not in ALLOWED_READ_EXTENSIONS:
            raise ValueError(
                f"Unsupported file format '{ext}'. Allowed: {', '.join(sorted(ALLOWED_READ_EXTENSIONS))}"
            )
        if len(raw_bytes) == 0:
            raise ValueError(f"Uploaded file '{clean_name}' is empty.")
        if len(raw_bytes) > max_bytes:
            raise ValueError(
                f"Uploaded file '{clean_name}' exceeds {settings.max_file_size_mb} MB limit."
            )

        target = (UPLOAD_DIR / clean_name).resolve()
        if UPLOAD_DIR.resolve() not in target.parents:
            raise ValueError("Invalid upload target path.")
        target.write_bytes(raw_bytes)
        return str(target)

    def create_task(
        self,
        user_instruction: str,
        execution_mode: str = "standard",
        document_path: Optional[str] = None,
        output_filename: Optional[str] = None,
    ) -> dict[str, Any]:
        """Validate instruction and create a new task record."""
        if not user_instruction or not user_instruction.strip():
            raise ValueError("Please enter a task instruction before submitting.")

        clean_out = Path(output_filename).name if output_filename and output_filename.strip() else None
        return self.repo.create_task(
            user_instruction=user_instruction.strip(),
            execution_mode=execution_mode,
            document_path=document_path,
            output_file_path=clean_out,
        )

    def get_task_details(self, task_id: str) -> Optional[dict[str, Any]]:
        """Return a task along with its agent executions, logs, and approvals."""
        task = self.repo.get_task(task_id)
        if not task:
            return None
        return {
            "task": task,
            "executions": self.repo.list_agent_executions(task_id=task_id),
            "logs": self.repo.list_logs(task_id=task_id),
            "approvals": self.repo.list_approvals(task_id=task_id),
        }

    def list_tasks(self, limit: int = 100, status: Optional[str] = None) -> list[dict[str, Any]]:
        return self.repo.list_tasks(limit=limit, status=status)

    def delete_task(self, task_id: str) -> bool:
        return self.repo.delete_task(task_id)
