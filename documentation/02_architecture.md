# 02 — Architecture

> 🌐 **English** · [🇮🇹 Italiano](../documentazione/02_architettura.md)

MASS is organized in clearly separated **layers**. From top to bottom:

```
┌─────────────────────────────────────────────────────────────┐
│  Interfaces           streamlit_app.py + pages/   |  app/main.py (CLI)    │
│                       app/benchmark/projecteval_runner.py (benchmark CLI) │
├─────────────────────────────────────────────────────────────┤
│  UI backend           app/ui_backend/  (sessions, runner, theme, keys)   │
├─────────────────────────────────────────────────────────────┤
│  Orchestration        app/workflow.py  →  app/graph/  (LangGraph)        │
├─────────────────────────────────────────────────────────────┤
│  Agents               app/agents/  (BaseAgent + one agent per role)      │
│                       app/prompts/  (system prompts .txt)                │
├─────────────────────────────────────────────────────────────┤
│  LLM abstraction      app/llm/  (provider-agnostic client + registry)    │
├─────────────────────────────────────────────────────────────┤
│  Tools & checks       app/tools/  app/analysis/  (FileTool, TestTool, …) │
└─────────────────────────────────────────────────────────────┘
```

The guiding idea: **the graph decides *when* to act, the agents decide *what* to
generate, the LLM layer decides *with which model*, and the tools verify the result
deterministically.** Each layer depends only on the one below it.

---

## The LangGraph state machine

The graph is built in [`app/graph/builder.py`](../app/graph/builder.py) by the
`build_workflow(...)` function, which registers the nodes, the fixed edges, and the
conditional edges, then returns a compiled graph. The bootstrap is in
[`app/workflow.py`](../app/workflow.py) (`run_workflow`), which loads the configs,
builds the LLM registry, prepares the initial state (or restores it from a
checkpoint), and invokes the graph.

### The actual graph

```
START
 │
 ▼
requirement_analyzer ──▶ benchmark_contract ──▶ architect
                                                   │
                            ┌──────────────────────┤ route_after_architect
                            ▼                       ▼
                     planning_reviewer  ─────▶    coder ◀───────────────┐
                            │  route_after_             │               │
                            │  planning_review          │ route_after_  │
                            └──▶ architect (loop)        │  coder        │
                                                         ▼               │
                                                  static_analysis        │
                                                         │               │
                                                         ▼               │
                                                    test_writer          │
                                                         │ route_after_  │
                                          ┌──────────────┤ dynamic_tests │
                                          ▼              ▼               │
                              browser_test_writer     reviewer ─────────┘
                                ("website" only)         │  route_after_reviewer
                                          │              │  (approved / budget exhausted)
                                          └──────▶ reviewer / finalizer
                                                         │
                                                         ▼
                                                     finalizer ──▶ END
```

**Graph nodes** (the `nodes` dictionary in `builder.py`):

| Node | Type | What it does |
|---|---|---|
| `requirement_analyzer` | LLM | Formalizes the requirements from the user task. |
| `benchmark_contract` | Deterministic | Derives a "contract" (expected selectors/checklist) from the benchmark metadata. |
| `architect` | LLM | Produces the architecture plan. |
| `planning_reviewer` | LLM | Reviews the plan, approves it or requests changes. |
| `coder` | LLM + tools | Generates/updates the project files. |
| `static_analysis` | Deterministic | Static analysis of the generated project. |
| `test_writer` | LLM + tools | Writes and runs tests (pytest / `manage.py check`). |
| `browser_test_writer` | LLM + tools | Writes and runs Selenium tests (websites only). |
| `reviewer` | LLM + tools (read-only) | Qualitative review; approves or sends back to the coder. |
| `finalizer` | Deterministic | Computes the final status and writes `final_report.json`. |

> **Historical note.** Earlier versions of the system (documented in cards now
> archived outside the delivery) had `web_benchmark_validator` /
> `batch_benchmark_validator` nodes. They no longer exist: `app/validation/` is empty.
> Static verification today is the `static_analysis` node plus the *sanity* checks
> inside the `coder` (see below).

### Fixed and conditional edges

**Fixed** edges (`add_edge`):

- `START → requirement_analyzer`
- `requirement_analyzer → benchmark_contract → architect`
- `finalizer → END`

**Conditional** edges (`add_conditional_edges`) — the routing function reads the state
and returns the branch name:

| From | Routing function (`app/graph/routing.py` and `builder.py`) | Branches |
|---|---|---|
| `architect` | `route_after_architect` | `planning_reviewer` or `coder` (skips review if planning iterations are exhausted) |
| `planning_reviewer` | `route_after_planning_review` | `coder` if `review_status == "approved"`, otherwise back to `architect` |
| `coder` | `route_after_coder` | `static_analysis` / `test_writer` / `reviewer` / `finalizer` (based on the `run_static_analysis`, `run_dynamic_analysis` flags) |
| `static_analysis` | `route_after_static_analysis` | `test_writer` or `reviewer`/`finalizer` |
| `test_writer` | `route_after_dynamic_tests` | `browser_test_writer` if the project is a *website*; otherwise `reviewer`/`finalizer` |
| `browser_test_writer` | `route_after_browser_tests` | `reviewer` or `finalizer` |
| `reviewer` | `route_after_reviewer` | `coder` (if changes are needed and there is budget) or `finalizer` |

### The three loops and their limits

Defined in [`configs/system.yaml`](../configs/system.yaml) and loaded into `SystemConfig`:

| Loop | Counter | Limit (default) | Purpose |
|---|---|---|---|
| Planning | `planning_iteration` | `max_planning_iterations = 2` | Refine the plan before writing code. |
| Coding | `coding_iteration` | `max_coding_iterations = 4` | Fix the code after review. |
| Global | `global_iteration` | `max_global_iterations = 4` | Repeat the whole cycle if the project is not "completed". |

When a budget is exhausted, routing forces the exit toward `finalizer` instead of
continuing to loop (see `_coding_iterations_exhausted` in `builder.py` and
`route_after_reviewer` in `routing.py`).

---

## The shared state: `GraphState`

Defined in [`app/graph/state.py`](../app/graph/state.py) as a `TypedDict`
(`total=False`, so all keys are optional). It is the **only communication channel**
between nodes: each node receives the state and returns a partial update that LangGraph
merges into the global state.

Main fields (grouped by meaning):

- **Input & text artifacts:** `user_task`, `requirements`, `architecture_plan`,
  `planning_feedback`, `implementation_summary`, `reviewer_feedback`.
- **Check results:** `static_analysis_results`, `dynamic_test_results`,
  `browser_test_results`, `lint_results`, `validation_results`, `test_results`.
- **Counters & limits:** `planning_iteration`, `coding_iteration`,
  `global_iteration`, `max_planning_iterations`, `max_coding_iterations`,
  `max_global_iterations`.
- **Status:** `review_status`, `test_status`, `final_status`, `final_output_path`.
- **Benchmark:** `benchmark_context`, `benchmark_testcode`, `benchmark_checklist`,
  `benchmark_contract`, `benchmark_contract_compact`.
- **Behavior flags:** `skip_internal_tests`, `run_static_analysis`,
  `run_dynamic_analysis`, `use_agentic_tools`.
- **Tracing & I/O:** `messages`, `traces`, `files_touched`, `artifacts`,
  `workspace`, `event_callback`.

The initial state is produced by `build_initial_state(...)`. The `append_message` /
`append_trace` helpers accumulate the conversational log and the diagnostic traces
respectively (provider, model, duration, `finish_reason`, token usage).

---

## Checkpoint and resumption

Each node is wrapped by `_checkpointed_node` (in `builder.py`), which before executing:

1. creates a **pre-node snapshot** of the workspace (`prepare_pre_node_snapshot`),
2. saves a state **checkpoint** with `resume_node`, `last_completed_node`, and
   `status="in_progress"` (`save_checkpoint`, in `app/graph/checkpoint.py`).

If a run is interrupted, `run_workflow(..., resume_from_checkpoint=True)` reloads the
checkpoint, restores the workspace snapshot of the resume node, and starts the graph
from that node (`start_node = resume_node`). The `coder` node also records a per-
iteration code history (`record_code_history`).

---

## Where to look in the code

| Concept | File |
|---|---|
| Graph construction, nodes, edges | `app/graph/builder.py` |
| Routing functions | `app/graph/routing.py` (+ the `route_*` in `builder.py`) |
| State definition | `app/graph/state.py` |
| Bootstrap / resume | `app/workflow.py` |
| Checkpoint & snapshot | `app/graph/checkpoint.py`, `app/graph/code_history.py` |
| Iteration limits | `configs/system.yaml` → `app/llm/model_config.py` (`SystemConfig`) |

Continue with [03_agents.md](03_agents.md) for the details of each agent.
