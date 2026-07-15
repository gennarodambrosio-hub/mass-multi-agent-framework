# 02 — Architettura

MASS è organizzato in **strati** ben separati. Dall'alto verso il basso:

```
┌─────────────────────────────────────────────────────────────┐
│  Interfacce            streamlit_app.py + pages/   |  app/main.py (CLI)   │
│                        app/benchmark/projecteval_runner.py (CLI benchmark)│
├─────────────────────────────────────────────────────────────┤
│  Backend UI            app/ui_backend/  (sessioni, runner, tema, chiavi)  │
├─────────────────────────────────────────────────────────────┤
│  Orchestrazione        app/workflow.py  →  app/graph/  (LangGraph)        │
├─────────────────────────────────────────────────────────────┤
│  Agenti                app/agents/  (BaseAgent + un agente per ruolo)     │
│                        app/prompts/  (system prompt .txt)                 │
├─────────────────────────────────────────────────────────────┤
│  Astrazione LLM        app/llm/  (client provider-agnostic + registry)    │
├─────────────────────────────────────────────────────────────┤
│  Strumenti & verifiche app/tools/  app/analysis/  (FileTool, TestTool, …) │
└─────────────────────────────────────────────────────────────┘
```

L'idea guida: **il grafo decide *quando* agire, gli agenti decidono *cosa* generare,
il layer LLM decide *con quale modello*, gli strumenti verificano il risultato in
modo deterministico.** Ogni strato dipende solo da quello sotto.

---

## La macchina a stati LangGraph

Il grafo è costruito in [`app/graph/builder.py`](../app/graph/builder.py) dalla
funzione `build_workflow(...)`, che registra i nodi, gli archi fissi e gli archi
condizionali, poi restituisce un grafo compilato. Il bootstrap è in
[`app/workflow.py`](../app/workflow.py) (`run_workflow`), che carica le config,
costruisce il registry LLM, prepara lo stato iniziale (o lo ripristina da
checkpoint) e invoca il grafo.

### Il grafo reale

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
                                (solo "website")         │  route_after_reviewer
                                          │              │  (approved / budget esaurito)
                                          └──────▶ reviewer / finalizer
                                                         │
                                                         ▼
                                                     finalizer ──▶ END
```

**Nodi del grafo** (dizionario `nodes` in `builder.py`):

| Nodo | Tipo | Cosa fa |
|---|---|---|
| `requirement_analyzer` | LLM | Formalizza i requisiti dal task utente. |
| `benchmark_contract` | Deterministico | Deriva un "contratto" (selettori/checklist attesi) dai metadati del benchmark. |
| `architect` | LLM | Produce il piano architetturale. |
| `planning_reviewer` | LLM | Rivede il piano, approva o chiede modifiche. |
| `coder` | LLM + tool | Genera/aggiorna i file del progetto. |
| `static_analysis` | Deterministico | Analisi statica del progetto generato. |
| `test_writer` | LLM + tool | Scrive ed esegue test (pytest / `manage.py check`). |
| `browser_test_writer` | LLM + tool | Scrive ed esegue test Selenium (solo website). |
| `reviewer` | LLM + tool (read-only) | Revisione qualitativa; approva o rimanda al coder. |
| `finalizer` | Deterministico | Calcola lo stato finale e scrive `final_report.json`. |

> **Nota storica.** Versioni precedenti del sistema (documentate in schede ora
> archiviate fuori dalla consegna) avevano nodi `web_benchmark_validator` /
> `batch_benchmark_validator`. Non esistono
> più: `app/validation/` è vuota. La verifica statica oggi è il nodo
> `static_analysis` più i controlli di *sanity* dentro il `coder` (vedi sotto).

### Archi fissi e condizionali

Archi **fissi** (`add_edge`):

- `START → requirement_analyzer`
- `requirement_analyzer → benchmark_contract → architect`
- `finalizer → END`

Archi **condizionali** (`add_conditional_edges`) — la funzione di routing legge lo
stato e restituisce il nome del ramo:

| Da | Funzione di routing (`app/graph/routing.py` e `builder.py`) | Rami |
|---|---|---|
| `architect` | `route_after_architect` | `planning_reviewer` oppure `coder` (salta la review se le iterazioni di planning sono esaurite) |
| `planning_reviewer` | `route_after_planning_review` | `coder` se `review_status == "approved"`, altrimenti torna ad `architect` |
| `coder` | `route_after_coder` | `static_analysis` / `test_writer` / `reviewer` / `finalizer` (in base ai flag `run_static_analysis`, `run_dynamic_analysis`) |
| `static_analysis` | `route_after_static_analysis` | `test_writer` oppure `reviewer`/`finalizer` |
| `test_writer` | `route_after_dynamic_tests` | `browser_test_writer` se il progetto è *website*; altrimenti `reviewer`/`finalizer` |
| `browser_test_writer` | `route_after_browser_tests` | `reviewer` oppure `finalizer` |
| `reviewer` | `route_after_reviewer` | `coder` (se servono modifiche e c'è budget) oppure `finalizer` |

### I tre loop e i loro limiti

Definiti in [`configs/system.yaml`](../configs/system.yaml) e caricati in `SystemConfig`:

| Loop | Contatore | Limite (default) | A cosa serve |
|---|---|---|---|
| Planning | `planning_iteration` | `max_planning_iterations = 2` | Rifinire il piano prima di scrivere codice. |
| Coding | `coding_iteration` | `max_coding_iterations = 4` | Correggere il codice dopo la review. |
| Globale | `global_iteration` | `max_global_iterations = 4` | Ripetere l'intero ciclo se il progetto non è "completed". |

Quando un budget si esaurisce, il routing forza l'uscita verso `finalizer` invece di
continuare a ciclare (vedi `_coding_iterations_exhausted` in `builder.py` e
`route_after_reviewer` in `routing.py`).

---

## Lo stato condiviso: `GraphState`

Definito in [`app/graph/state.py`](../app/graph/state.py) come `TypedDict`
(`total=False`, quindi tutte le chiavi sono opzionali). È l'**unico canale di
comunicazione** tra i nodi: ogni nodo riceve lo stato e ne restituisce un
aggiornamento parziale che LangGraph fonde nello stato globale.

Campi principali (raggruppati per significato):

- **Input & artefatti testuali:** `user_task`, `requirements`, `architecture_plan`,
  `planning_feedback`, `implementation_summary`, `reviewer_feedback`.
- **Esiti delle verifiche:** `static_analysis_results`, `dynamic_test_results`,
  `browser_test_results`, `lint_results`, `validation_results`, `test_results`.
- **Contatori & limiti:** `planning_iteration`, `coding_iteration`,
  `global_iteration`, `max_planning_iterations`, `max_coding_iterations`,
  `max_global_iterations`.
- **Stato:** `review_status`, `test_status`, `final_status`, `final_output_path`.
- **Benchmark:** `benchmark_context`, `benchmark_testcode`, `benchmark_checklist`,
  `benchmark_contract`, `benchmark_contract_compact`.
- **Flag di comportamento:** `skip_internal_tests`, `run_static_analysis`,
  `run_dynamic_analysis`, `use_agentic_tools`.
- **Tracciamento & I/O:** `messages`, `traces`, `files_touched`, `artifacts`,
  `workspace`, `event_callback`.

Lo stato iniziale è prodotto da `build_initial_state(...)`. Gli helper
`append_message` / `append_trace` accumulano rispettivamente il log conversazionale
e le tracce diagnostiche (provider, modello, durata, `finish_reason`, usage token).

---

## Checkpoint e ripartenza

Ogni nodo è avvolto da `_checkpointed_node` (in `builder.py`), che prima di eseguire:

1. crea uno **snapshot pre-nodo** del workspace (`prepare_pre_node_snapshot`),
2. salva un **checkpoint** dello stato con `resume_node`, `last_completed_node` e
   `status="in_progress"` (`save_checkpoint`, in `app/graph/checkpoint.py`).

Se una run viene interrotta, `run_workflow(..., resume_from_checkpoint=True)`
ricarica il checkpoint, ripristina lo snapshot del workspace del nodo di ripresa e
fa partire il grafo da quel nodo (`start_node = resume_node`). Il nodo `coder`
registra inoltre uno storico del codice per iterazione (`record_code_history`).

---

## Dove guardare nel codice

| Concetto | File |
|---|---|
| Costruzione del grafo, nodi, archi | `app/graph/builder.py` |
| Funzioni di routing | `app/graph/routing.py` (+ le `route_*` in `builder.py`) |
| Definizione dello stato | `app/graph/state.py` |
| Bootstrap / resume | `app/workflow.py` |
| Checkpoint & snapshot | `app/graph/checkpoint.py`, `app/graph/code_history.py` |
| Limiti di iterazione | `configs/system.yaml` → `app/llm/model_config.py` (`SystemConfig`) |

Prosegui con [03_agenti.md](03_agenti.md) per il dettaglio di ciascun agente.
