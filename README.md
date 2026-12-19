# AgentOS

A local-first, deterministic multi-agent orchestration engine built on **LangGraph**, **Ollama**, **SQLite**, and **Streamlit**. Designed for single-node CPU execution within an 8 GB RAM envelope, AgentOS coordinates specialized logical agents over a shared typed state graph with persistent checkpointing, bounded retry semantics, AST-sandboxed tool execution, and human-in-the-loop (HITL) interrupt gates.

---

## Architectural Overview

AgentOS avoids distributed broker overhead (Redis, Celery, external vector stores) in favor of a **single-process, sequential state-machine architecture** backed by two SQLite databases in WAL mode:
1. **Operational Store (`database/agentos.db`)** — Relational storage for task lifecycles, per-agent execution telemetry, long-term memory records, approval gates, structured logs, and runtime configuration.
2. **Graph Checkpointer (`database/checkpoints.db`)** — `langgraph-checkpoint-sqlite` (`SqliteSaver`) persisting serialized `AgentOSState` snapshots at every superstep, enabling crash-safe resumption and multi-turn `interrupt()` / `Command(resume=...)` workflows across process restarts.

```mermaid
flowchart LR
    UI["Streamlit Control Plane (app.py)"] --> TS["TaskService"]
    UI --> ES["ExecutionService"]
    UI --> AS["ApprovalService"]

    ES -->|"Shared ChatOllama"| LLM["LLMService (Single Model Instance)"]
    ES -->|"thread_id = task_id"| LG["LangGraph StateGraph"]
    LG <-->|"Superstep Snapshots"| CKPT[("checkpoints.db")]

    TS <--> REPO["AgentOSRepository"]
    ES <--> REPO
    AS <--> REPO
    REPO <--> DB[("agentos.db (SQLite WAL)")]
```

---

## Orchestration Engine Mechanics

The core orchestration pipeline is implemented in `orchestration/graph.py`, `orchestration/nodes.py`, `orchestration/routing.py`, and `orchestration/state.py`.

### 1. Strongly Typed Shared State (`AgentOSState`)
Every node reads from and emits partial updates to a single `TypedDict` (`AgentOSState`) containing:
- **Identity & Inputs:** `task_id`, `user_instruction`, `task_type`, `execution_mode`, `document_path`, `output_filename`.
- **Planning & Execution:** `execution_plan`, `math_expression`, `current_agent`, `research_results`, `analysis_results`, `final_output`.
- **Reliability & Governance:** `approval_status` (`not_required | pending | approved | rejected`), `approval_id`, `rejection_reason`, `errors`, `retry_count`, `max_retries`, `completed`, `execution_logs`.

### 2. StateGraph Topology & Conditional Routing

```mermaid
stateDiagram-v2
    [*] --> supervisor
    supervisor --> task_planner
    task_planner --> research_agent

    research_agent --> research_agent : errors & retry_count <= max_retries
    research_agent --> result_validation : errors & retries exhausted
    research_agent --> analysis_agent : ok

    analysis_agent --> analysis_agent : errors & retry_count <= max_retries
    analysis_agent --> result_validation : errors & retries exhausted
    analysis_agent --> writer_agent : ok

    writer_agent --> writer_agent : errors & retry_count <= max_retries
    writer_agent --> result_validation : errors & retries exhausted
    writer_agent --> approval_check : ok

    approval_check --> result_validation : approved / rejected / not_required
    result_validation --> memory_persistence : completed == true
    result_validation --> [*] : failed / rejected
    memory_persistence --> [*]
```

- **Bounded Retries:** Failures inside `research_agent`, `analysis_agent`, or `writer_agent` increment `retry_count` and persist the error in `agent_executions`. Conditional edges (`route_after_research`, `route_after_analysis`, `route_after_writer`) allow at most `max_retries` (default `2`) before routing to `result_validation` to terminate cleanly without infinite loops.
- **Deterministic Fallback Planning:** `agents/supervisor.py` prompts the local model for a strict JSON plan (`task_type`, `plan`, `math_expression`). When small quantized models (`0.5B`–`1.5B`) emit malformed JSON, `_heuristic_plan()` deterministically classifies the instruction and extracts arithmetic expressions so the pipeline never stalls on parser errors.

### 3. Human-in-the-Loop Interrupt & Resume Protocol
Consequential operations (overwriting an existing file in `outputs/` or running in `require_approval` mode) are gated by `approval_check_node`:
1. **Detection:** `check_output_write()` checks whether the target path exists inside `outputs/`.
2. **Persistence Before Pause:** `ApprovalService.request_approval()` writes a `pending` record into `approvals` and transitions the parent task to `waiting_approval`.
3. **Graph Suspension:** `langgraph.types.interrupt(...)` suspends the graph and flushes the checkpoint to `checkpoints.db`.
4. **Idempotent Resumption:** When an operator clicks **Approve** or **Reject** in the Approval Center, `ExecutionService.resume_after_approval()` invokes `graph.invoke(Command(resume={"approved": ..., "reason": ...}), config={"configurable": {"thread_id": task_id}})`. Because LangGraph replays the interrupted node from its entry point, `approval_check_node` checks `repo.list_approvals(task_id=task_id)` and reuses the existing `approval_id` instead of creating duplicate approval records.
5. **Enforcement:** Rejected operations never invoke `write_safe_output()`; approved operations pass `allow_overwrite=True` into `result_validation`.

---

## Resource Optimization Strategy (8 GB RAM / CPU-Only)

- **Single Shared Model Instance:** `LLMService` (`services/llm_service.py`) maintains a thread-safe singleton `ChatOllama` instance. All four logical agents (`Supervisor`, `Researcher`, `Analyst`, `Writer`) multiplex over this single loaded model sequentially, avoiding concurrent KV-cache allocations.
- **Bounded Document Ingestion:** `tools/file_reader.py` enforces a 5 MB file-size ceiling and truncates extracted text (`.txt`, `.md`, `.pdf` via `pypdf`) at `12,000` characters, keeping prompt contexts within `OLLAMA_NUM_CTX=4096`.
- **Automatic Local Model Resolution:** Defaults to `qwen2.5:1.5b` with `qwen2.5:0.5b` fallback; if neither is pulled locally, `resolve_model_name()` falls back to the first available Ollama model so local setups run out of the box.

---

## Security & Sandboxing Controls

Model outputs and tool arguments are treated as untrusted input:
- **AST-Restricted Calculator (`tools/calculator.py`):** Uses `ast.parse(..., mode="eval")` with an explicit node-type and operator allowlist (`+`, `-`, `*`, `/`, `//`, `%`, `**`, `abs`, `round`, `min`, `max`, `sum`, `sqrt`) and exponent bounds (`<= 1000`). No `eval()` or `exec()`.
- **Path Traversal & Extension Allowlisting (`tools/file_reader.py`):** Rejects `..` path segments, enforces `Path.resolve()` root containment (`uploads/` for reads, `outputs/` for writes), and restricts extensions to `{.txt, .md, .markdown, .pdf}` on read and `{.md, .txt}` on write.
- **No Shell or Arbitrary Code Execution:** Agents have zero access to `subprocess`, `os.system`, or arbitrary filesystem paths.

---

## Relational Schema (`database/agentos.db`)

| Table | Primary Key | Purpose |
| :--- | :--- | :--- |
| `tasks` | `id` (UUID) | Instruction, category, mode, status, output path, final Markdown, duration, timestamps |
| `agent_executions` | `id` (Auto) | Per-agent execution timeline, role, input/output summaries, error messages, latency |
| `memories` | `id` (Auto) | Long-term persisted task summaries, facts, preferences, and project context |
| `approvals` | `id` (UUID) | Pending/decided HITL clearance requests, target resource, rejection reason |
| `execution_logs` | `id` (Auto) | Chronological structured logs (`INFO`, `WARNING`, `ERROR`) per task and agent |
| `application_settings` | `key` | Runtime settings (`active_model`, `max_retries`, `memory_enabled`) |

---

## Project Structure

```text
agentos/
├── app.py                        # Streamlit entry point & sidebar system status
├── config.py                     # Pydantic BaseSettings configuration
├── requirements.txt              # Minimal CPU-friendly dependencies
├── .env.example                  # Environment variable template
├── agents/
│   ├── supervisor.py             # Task classification & JSON/heuristic planning
│   ├── researcher.py             # Document extraction, search, math, memory lookup
│   ├── analyst.py                # Pattern analysis & verified facts vs. gaps
│   └── writer.py                 # Structured Markdown report synthesis
├── orchestration/
│   ├── state.py                  # AgentOSState TypedDict
│   ├── routing.py                # Conditional edges & bounded retry logic
│   ├── nodes.py                  # Bound LangGraph nodes & interrupt() gate
│   └── graph.py                  # StateGraph compilation
├── tools/
│   ├── calculator.py             # Safe AST math evaluator
│   ├── file_reader.py            # Sandboxed TXT/MD/PDF reader & safe output writer
│   └── document_search.py        # Line-scored local keyword search
├── memory/
│   ├── database.py               # SQLite schema & non-destructive initialization
│   ├── repository.py             # Relational CRUD repository
│   └── checkpoints.py            # LangGraph SqliteSaver context manager
├── human_approval/
│   └── approval_service.py       # HITL approval & rejection state transitions
├── services/
│   ├── llm_service.py            # Singleton ChatOllama manager & health checks
│   ├── task_service.py           # Upload validation & task lifecycle queries
│   └── execution_service.py      # Graph execution & Command(resume=...) runner
├── ui/                           # 8-page dark workspace dashboard
└── tests/                        # Offline pytest suite with MockAgentLLM
```

---

## Setup & Execution (Windows 10/11)

```powershell
# 1. Pull a lightweight local model in Ollama
ollama pull qwen2.5:1.5b

# 2. Create virtual environment and install dependencies
cd agentos
python -m venv venv
.\venv\Scripts\pip.exe install -r requirements.txt

# 3. Launch the dashboard
.\venv\Scripts\streamlit.exe run app.py
```

### Running the Automated Test Suite
Tests use `MockAgentLLM` (`tests/conftest.py`) to verify database integrity, tool sandboxing, agent pipelines, bounded retry limits, and LangGraph `interrupt()`/`resume` semantics without requiring live LLM inference:
```powershell
.\venv\Scripts\pytest.exe tests -v
```
