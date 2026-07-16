# 04 — Workflow & orchestration

> 🌐 **English** · [🇮🇹 Italiano](../documentazione/04_workflow.md)

This section explains **how** the graph holds the agents together: the execution order,
the routing decisions, the loops, and resumption. The reference code is
[`app/graph/builder.py`](../app/graph/builder.py),
[`app/graph/routing.py`](../app/graph/routing.py), and
[`app/workflow.py`](../app/workflow.py).

## Bootstrap: `run_workflow`

`run_workflow(...)` (in `app/workflow.py`) is the entry point of every execution, both
from the CLI and the UI. It does, in order:

1. **Loads the configurations:** `load_model_configs(models_config_path)` and
   `load_system_config(system_config_path)`.
2. **Builds the LLM registry:** `create_llm_registry(model_configs)` → one client per
   role (see [05_llm_provider.md](05_llm_provider.md)).
3. **Prepares the initial state** with `build_initial_state(...)`, or **restores it from
   a checkpoint** if `resume_from_checkpoint=True` (sets `start_node = resume_node` and
   restores the workspace snapshot).
4. **Applies any overrides** (`initial_overrides`), including `event_callback` for
   streaming events to the UI.
5. **Compiles and invokes the graph:** `build_workflow(...).invoke(initial_state)`.

It returns the final state, from which the entry point extracts `final_status`,
`implementation_summary`, `test_results`, `final_output_path`.

## Typical sequence of a run

```
requirement_analyzer   → formalizes the requirements
benchmark_contract     → (benchmark only) derives the selectors/features contract
architect              → produces the plan
  ⇄ planning_reviewer  → approves or sends back (max 2 iterations)
coder                  → writes generated_project/  (+ lint + Django sanity)
static_analysis        → deterministic checks on the project
test_writer            → writes and runs pytest
browser_test_writer    → (website only) writes and runs Selenium
reviewer               → qualitative review / fix advisor
  ⇄ coder              → fixing cycles (max 4 iterations)
finalizer              → final report + status
END
```

## The routing functions in detail

The routing functions receive the state and return the **key of the next branch**. They
are the real "control logic" of the system.

| Function | Where | Decision |
|---|---|---|
| `route_after_architect` | `routing.py` | If `planning_iteration >= max_planning_iterations` → `coder`; otherwise `planning_reviewer`. |
| `route_after_planning_review` | `routing.py` | `coder` if `review_status == "approved"`; otherwise `architect`. |
| `route_after_coder` | `builder.py` | `static_analysis` if `run_static_analysis`; then `test_writer` if `run_dynamic_analysis`; otherwise `reviewer` or `finalizer` (if the coding budget is exhausted). |
| `route_after_static_analysis` | `builder.py` | `test_writer` if `run_dynamic_analysis`; otherwise `reviewer`/`finalizer`. |
| `route_after_dynamic_tests` | `builder.py` | If the Django check failed → `reviewer`/`finalizer`; if a *website* project → `browser_test_writer`; otherwise `reviewer`/`finalizer`. |
| `route_after_browser_tests` | `builder.py` | `reviewer` if there is budget, otherwise `finalizer`. |
| `route_after_reviewer` | `routing.py` | `end` (→`finalizer`) if approved or the coding budget is exhausted; otherwise `coder`. |

The shared predicate `_coding_iterations_exhausted(state)` checks
`coding_iteration >= max_coding_iterations`: when it is true, the "back to the coder"
branches become "go to the finalizer", avoiding infinite loops.

## The behavior flags

Some state keys modulate the path without changing the graph:

| Flag | Effect |
|---|---|
| `run_static_analysis` | If false, skips the `static_analysis` node. |
| `run_dynamic_analysis` | If false, skips `test_writer` (and therefore the browser tests). |
| `skip_internal_tests` | In benchmarks with external evaluation, internal tests do not weigh on the final status. |
| `use_agentic_tools` | Enables the ReAct tool-calling loop in `coder` and `reviewer`. |

## The checkpoints (resumption)

Each node is wrapped by `_checkpointed_node`, which before executing saves:

- a **workspace snapshot** (`prepare_pre_node_snapshot`), to be able to return to the
  file state before that node;
- a **state checkpoint** (`save_checkpoint`) with `current_node`, `resume_node`,
  `last_completed_node`, and `status`.

If a run is interrupted (crash, timeout, closing), relaunching it with
`resume_from_checkpoint=True` makes the system resume from the right node without redoing
everything. `_infer_last_completed_node` reconstructs where to restart based on the
observed state. The `coder` also saves a per-iteration code history
(`record_code_history`), useful for comparing attempts.

## Observability

During execution each agent emits **events** (`emit_agent_event` in
`app/observability/events.py`): `start`, `prompt`, `output`, `tool`, `end`, `error`. In
the UI these events are streamed in real time (through `event_callback` and a
thread-safe queue, see `app/ui_backend/agent_runner.py`) and shown in the chat timeline.
In addition, each LLM call saves a **transcript** to disk
(`workspace/artifacts/agent_transcripts/`) and a **trace** in the state, so a run is
fully inspectable afterwards.

## Output of a run

At the end, in the workspace you find:

- `artifacts/final_report.json` — the summary report (status, iterations, outcomes, traces).
- `artifacts/implementation_summary.md` — the summary of the last coding pass.
- `artifacts/benchmark_contract.json` — (in benchmarks) the derived contract.
- `artifacts/agent_transcripts/` — the prompts and responses of every LLM call.
- `generated_project/` — the software project actually generated.
