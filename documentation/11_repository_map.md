# 11 — Repository map

> 🌐 **English** · [🇮🇹 Italiano](../documentazione/11_mappa_repository.md)

Folder-by-folder reference.

## Root

| File | Role |
|---|---|
| `streamlit_app.py` | Control Center entrypoint (dashboard). |
| `start_ui.command` / `start_ui.bat` | Zero-config launcher (macOS/Windows). |
| `requirements.txt` | Python dependencies. |
| `pytest.ini` | System test config. |
| `README.md` | Landing page + documentation index. |
| `MASS_logo.png` | Project logo. |

## `app/` — the heart of the system

| Path | Content |
|---|---|
| `app/main.py` | CLI entrypoint for a single task. |
| `app/workflow.py` | State-machine bootstrap/resume (`run_workflow`). |
| `app/graph/builder.py` | LangGraph graph construction: nodes, edges, routing, finalizer. |
| `app/graph/state.py` | `GraphState` (shared state) + `build_initial_state`. |
| `app/graph/routing.py` | Conditional routing functions. |
| `app/graph/checkpoint.py`, `code_history.py` | Checkpoints, workspace snapshots, code history. |
| `app/agents/base_agent.py` | Base class: LLM calls, retry, token escalation, tool loop. |
| `app/agents/*.py` | One file per agent (requirement analyzer, architect, planning reviewer, coder, test writer, browser test writer, reviewer, benchmark contract, single agent). |
| `app/prompts/*.txt` | System prompts for each agent + per-project-type modules. |
| `app/llm/base_client.py` | `BaseLLMClient` interface + `ChatMessage`/`ModelResponse`/`ModelCapabilities`. |
| `app/llm/registry.py` | `LLMRegistry` (provider→class) + `MockLLMClient`. |
| `app/llm/factory.py` | `create_llm_registry`: one client per role. |
| `app/llm/model_config.py` | Parsing of `configs/*.yaml` into `RoleModelConfig`/`SystemConfig`. |
| `app/llm/providers/*.py` | Concrete clients: `openai_compatible`, `gemini_native`, `mistral`. |
| `app/tools/file_tools.py` | `FileTool`: workspace I/O + Django sanity (migrate + homepage). |
| `app/tools/test_tools.py` | `TestTool`: pytest execution and `manage.py check`. |
| `app/tools/agent_tools.py` | Tools for the agentic loop (read/write/grep/validate/pytest/django). |
| `app/analysis/static_analyzer.py` | Deterministic static analysis of the generated project. |
| `app/benchmark/projecteval_runner.py` | ProjectEval benchmark runner + scoring. |
| `app/benchmark/contract.py` | Benchmark contract construction. |
| `app/benchmark/opencode_runner.py` | Integration with the external `opencode` tool (alternative core-mode). |
| `app/observability/events.py` | Agent event emission. |
| `app/ui_backend/session_manager.py` | Session/result persistence and aggregation. |
| `app/ui_backend/agent_runner.py` | Running a chat run in a thread + event streaming. |
| `app/ui_backend/benchmark_runner.py` | Launch/monitor the benchmark runner from the UI. |
| `app/ui_backend/config_manager.py` | Materialization of session configs. |
| `app/ui_backend/models.py` | Request dataclasses (`BenchmarkRequest`, `RoleSettings`). |
| `app/ui_backend/projecteval_data.py` | Dataset loading for the Benchmark page. |
| `app/ui_backend/theme.py`, `user_keys.py`, `project_server.py` | UI theme, `.env` key management, project server. |

## Other folders

| Path | Content |
|---|---|
| `pages/` | Streamlit pages: Chat, Benchmark, Sessions, Detail, Comparison. |
| `configs/` | `models_*.yaml` (role→model) + `system.yaml` (limits) + examples. |
| `tests/` | MASS automated tests. |
| `documentazione/` | This handbook (Italian) — main, up-to-date documentation. |
| `documentation/` | English translation of the handbook. |

> **Note.** The ProjectEval benchmark dataset/framework is **not bundled** in this
> repository; add it under `external/ProjectEval/` to run the benchmarks (see
> [08_benchmark.md](08_benchmark.md)). Runtime outputs (`sessions/`, generated
> workspaces) are recreated at runtime and are git-ignored.
