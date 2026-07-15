# 11 — Mappa del repository

Riferimento cartella per cartella. I conteggi di riga sono indicativi.

## Root

| File | Ruolo |
|---|---|
| `streamlit_app.py` | Entrypoint del Control Center (dashboard). |
| `start_ui.command` / `start_ui.bat` / `Start UI.app` | Launcher zero-config (macOS/Windows). |
| `requirements.txt` | Dipendenze Python. |
| `pytest.ini` | Config dei test del sistema. |
| `README.md` | Landing page + indice della documentazione. |
| `manager.py`, `models.py`, `storage.py`, `todo.py` | Utility/script di supporto. |

## `app/` — il cuore del sistema

| Percorso | Contenuto |
|---|---|
| `app/main.py` | Entrypoint CLI per un singolo task. |
| `app/workflow.py` | Bootstrap/resume della macchina a stati (`run_workflow`). |
| `app/graph/builder.py` | Costruzione del grafo LangGraph: nodi, archi, routing, finalizer. |
| `app/graph/state.py` | `GraphState` (stato condiviso) + `build_initial_state`. |
| `app/graph/routing.py` | Funzioni di routing condizionale. |
| `app/graph/checkpoint.py`, `code_history.py` | Checkpoint, snapshot del workspace, storico del codice. |
| `app/agents/base_agent.py` | Classe base: chiamate LLM, retry, escalation token, tool loop. |
| `app/agents/*.py` | Un file per agente (requirement analyzer, architect, planning reviewer, coder, test writer, browser test writer, reviewer, benchmark contract, single agent). |
| `app/prompts/*.txt` | System prompt di ogni agente + moduli per tipo di progetto. |
| `app/llm/base_client.py` | Interfaccia `BaseLLMClient` + `ChatMessage`/`ModelResponse`/`ModelCapabilities`. |
| `app/llm/registry.py` | `LLMRegistry` (provider→classe) + `MockLLMClient`. |
| `app/llm/factory.py` | `create_llm_registry`: un client per ruolo. |
| `app/llm/model_config.py` | Parsing dei `configs/*.yaml` in `RoleModelConfig`/`SystemConfig`. |
| `app/llm/providers/*.py` | Client concreti: `openai_compatible`, `gemini_native`, `mistral`. |
| `app/tools/file_tools.py` | `FileTool`: I/O sul workspace + sanity Django (migrate + homepage). |
| `app/tools/test_tools.py` | `TestTool`: esecuzione pytest e `manage.py check`. |
| `app/tools/agent_tools.py` | Tool per il loop agentico (read/write/grep/validate/pytest/django). |
| `app/analysis/static_analyzer.py` | Analisi statica deterministica del progetto generato. |
| `app/benchmark/projecteval_runner.py` | Runner del benchmark ProjectEval + scoring. |
| `app/benchmark/contract.py` | Costruzione del contratto di benchmark. |
| `app/benchmark/opencode_runner.py` | Integrazione col tool esterno `opencode` (core-mode alternativo). |
| `app/observability/events.py` | Emissione eventi degli agenti. |
| `app/ui_backend/session_manager.py` | Persistenza e aggregazione delle sessioni/risultati. |
| `app/ui_backend/agent_runner.py` | Esecuzione di una chat run in thread + streaming eventi. |
| `app/ui_backend/benchmark_runner.py` | Avvio/monitoraggio del runner di benchmark dalla UI. |
| `app/ui_backend/config_manager.py` | Materializzazione delle config di sessione. |
| `app/ui_backend/models.py` | Dataclass di richiesta (`BenchmarkRequest`, `RoleSettings`). |
| `app/ui_backend/projecteval_data.py` | Caricamento del dataset per la pagina Benchmark. |
| `app/ui_backend/theme.py`, `user_keys.py`, `project_server.py` | Tema UI, gestione chiavi `.env`, server dei progetti. |

## Altre cartelle

| Percorso | Contenuto |
|---|---|
| `pages/` | Pagine Streamlit: Chat, Benchmark, Sessioni, Dettaglio, Confronto. |
| `configs/` | `models_*.yaml` (ruolo→modello) + `system.yaml` (limiti) + esempi. |
| `external/ProjectEval/` | Dataset e framework del benchmark. Gli output generati (`experiments/`, `log/`, `test/`, `official-result/`) sono esclusi via `.gitignore`. |
| `sessions/` | Output persistenti delle run (creato a runtime; escluso dai commit di codice). |
| `tests/` | Test automatici del sistema MASS. |
| `documentazione/` | **Questo handbook** — documentazione principale e aggiornata (include l'appendice vLLM). |
| `appunti_personali_vecchi/` | Note storiche e log dei setup HPC. **Escluse dalla consegna** (gitignored); parte del contenuto è datato. |
