"""Tests for SQLite database initialization, tasks, and memory persistence."""

from memory.database import DatabaseManager


def test_database_init_and_non_destructive(temp_db):
    db, repo = temp_db
    health = db.health_check()
    assert health["connected"] is True
    assert "tasks" in health["counts"]

    task = repo.create_task("Analyze requirements")
    assert task["status"] == "pending"

    # Re-running initialize() must NOT overwrite existing data
    db2 = DatabaseManager(db_path=db.db_path)
    db2.initialize()
    fetched = repo.get_task(task["id"])
    assert fetched is not None
    assert fetched["user_instruction"] == "Analyze requirements"


def test_task_status_updates_and_delete(temp_db):
    _, repo = temp_db
    task = repo.create_task("Test task", task_type="general")
    updated = repo.update_task(task["id"], status="completed", final_output="# Done")
    assert updated["status"] == "completed"
    assert updated["final_output"] == "# Done"

    stats = repo.get_task_stats()
    assert stats["total"] == 1
    assert stats["completed"] == 1

    assert repo.delete_task(task["id"]) is True
    assert repo.get_task(task["id"]) is None


def test_memory_persistence_search_and_delete(temp_db):
    _, repo = temp_db
    mem_id = repo.add_memory("AgentOS runs locally on 8 GB RAM.", category="project_context")
    assert mem_id > 0

    found = repo.list_memories(search_query="8 GB RAM")
    assert len(found) == 1
    assert found[0]["category"] == "project_context"

    assert repo.delete_memory(mem_id) is True
    assert repo.list_memories(search_query="8 GB RAM") == []
