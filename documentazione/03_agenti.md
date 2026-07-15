# 03 — Gli agenti

Ogni agente è una classe in [`app/agents/`](../app/agents/) che eredita da
**`BaseAgent`** ([`app/agents/base_agent.py`](../app/agents/base_agent.py)) e
implementa il metodo `run(state) -> aggiornamento_di_stato`. Il system prompt di
ciascuno è un file di testo in [`app/prompts/`](../app/prompts/); il modello usato
è deciso dal ruolo omonimo nei `configs/models_*.yaml`.

## `BaseAgent`: il motore comune

`BaseAgent` fornisce a tutti gli agenti:

- **`generate_text_with_trace(...)`** — una chiamata LLM che emette eventi di
  osservabilità (`start`/`prompt`/`output`/`end`), salva un *transcript* JSON
  (prompt + risposta) in `workspace/artifacts/agent_transcripts/` e produce una
  *trace* (provider, modello, durata, `finish_reason`, token usage).
- **`_invoke_model(...)`** — la singola chiamata al modello con **due meccanismi di
  robustezza**: retry sulle risposte vuote/troppo corte e **escalation di
  `max_tokens`** quando la risposta viene troncata (`finish_reason = MAX_TOKENS`/
  `LENGTH`). Il budget cresce di un fattore `1.6` fino a `MAX_TOKENS_MAX_ESCALATIONS`
  (3) o al `max_context` del modello, con un breve backoff. *(Questo sostituisce il
  vecchio comportamento "dormi 120s e ripeti identico" descritto in alcune schede
  storiche non più incluse nella consegna.)*
- **`generate_parsed_payload_with_retries(...)`** — genera, fa il *parsing* (es. JSON)
  e ritenta con istruzioni correttive se il parsing fallisce, con un eventuale
  `fallback_factory` come rete di sicurezza.
- **`run_tool_loop(...)`** — il **loop agentico ReAct**: il modello chiama tool
  (function-calling) finché non produce una risposta finale. Usato solo quando il
  flag di stato `use_agentic_tools` è attivo (vedi coder e reviewer). Include
  compattazione del contesto (elisione dei risultati di tool superati) per non far
  esplodere la finestra.

I ruoli mappati a modelli sono definiti dalla config; i ruoli richiesti sono elencati
in `app/llm/factory.py` (`REQUIRED_WORKFLOW_ROLES`).

---

## Panoramica rapida

| Agente | Ruolo (config) | LLM? | Prompt | Tool |
|---|---|---|---|---|
| RequirementAnalyzerAgent | `requirement_analyzer` | ✅ | `requirement_analyzer.txt` | — |
| BenchmarkContractAgent | *(usa il client di `requirement_analyzer`)* | ❌ deterministico | `benchmark_contract.txt` | — |
| ArchitectAgent | `architect` | ✅ | `architect.txt` | — |
| PlanningReviewerAgent | `planning_reviewer` | ✅ | `planning_reviewer.txt` | — |
| CoderAgent | `coder` | ✅ | `coder.txt` (+ moduli) | FileTool, (TestTool in agentic) |
| *static_analysis* (nodo) | — | ❌ deterministico | — | `analyze_generated_project` |
| TestWriterAgent | `test_writer` | ✅ | `test_writer.txt` | FileTool + TestTool (pytest) |
| BrowserTestWriterAgent | `browser_test_writer`*(fallback `test_writer`)* | ✅ | `browser_test_writer.txt` | FileTool + TestTool (Selenium) |
| ReviewerAgent | `reviewer` | ✅ | `reviewer.txt` (+ moduli) | FileTool **read-only** |
| *finalizer* (nodo) | — | ❌ deterministico | — | — |

---

## 1. RequirementAnalyzerAgent (`requirement_analyzer`)

- **File:** `app/agents/requirement_analyzer.py` · **Prompt:** `requirement_analyzer.txt`
- **Input (context):** `user_task`, `workspace`, e i metadati di benchmark
  (escludendo testcode/checklist/skeleton per non appesantire il prompt).
- **Output (stato):** `requirements` (testo formalizzato) e un `code_generation_request`
  standard per le fasi successive.
- **Nota:** è il **nodo di ingresso** del grafo; passa sempre a `benchmark_contract`.

## 2. BenchmarkContractAgent (deterministico)

- **File:** `app/agents/benchmark_contract.py` · **Logica:** `app/benchmark/contract.py`
- **Non è un LLM.** Se `benchmark_name == "projecteval"`, costruisce un **contratto**
  (`build_benchmark_contract`) a partire da tipo di progetto, stack, testcode e
  checklist del benchmark: in pratica l'insieme di **selettori/ID/feature attese**
  che il codice dovrà soddisfare. Produce anche una versione *compatta*
  (`benchmark_contract_compact`) da iniettare nei prompt degli altri agenti.
- **Output (stato):** `benchmark_contract`, `benchmark_contract_compact`; salva
  `artifacts/benchmark_contract.json`.
- Fuori dai benchmark, restituisce un contratto vuoto e non fa nulla.

## 3. ArchitectAgent (`architect`)

- **File:** `app/agents/architect.py` · **Prompt:** `architect.txt`
- **Input:** `user_task`, `requirements`, `planning_feedback` (dai giri precedenti),
  numero di iterazione e contratto compatto.
- **Output:** `architecture_plan` e incrementa `planning_iteration`.
- **Routing:** `route_after_architect` → se le iterazioni di planning sono esaurite va
  direttamente al `coder`, altrimenti al `planning_reviewer`.

## 4. PlanningReviewerAgent (`planning_reviewer`)

- **File:** `app/agents/planning_reviewer.py` · **Prompt:** `planning_reviewer.txt`
- **Input:** `requirements`, `architecture_plan`, iterazione, contratto compatto.
- **Output:** `planning_feedback` e `review_status` (`approved` / `needs_revision`).
  La decisione binaria è estratta da `parse_review_decision`
  (`app/agents/review_decision.py`): guarda la prima riga della risposta e cerca le
  parole chiave *"approved"* / *"changes requested"*.
- **Routing:** `route_after_planning_review` → `coder` se approvato, altrimenti torna
  ad `architect` (loop di planning).

## 5. CoderAgent (`coder`)

Il "cavallo da lavoro": genera e ripara i file del progetto sotto
`generated_project/`. È l'agente più complesso (`app/agents/coder.py`).

**Due modalità:**

- **Standard (default).** Il modello restituisce **un unico oggetto JSON**
  `{ "summary", "files": [{path, content}], "delete_paths": [...] }`. Il payload è
  validato e riparato (`_parse_payload`, con `_repair_common_json_issues` per gli
  errori JSON tipici), poi scritto su disco con `FileTool`.
- **Agentica** (se `use_agentic_tools` è attivo). Il modello **chiama i tool**
  (`read_file`, `write_file`, `grep`, `validate_python`, `run_pytest`, `django_check`,
  …) in un loop ReAct (`run_tool_loop`), costruendo/riparando il progetto passo passo.

**Prompt modulari.** Oltre a `coder.txt`, in base al tipo di progetto/stack vengono
concatenati moduli specifici (`_select_prompt_modules`): `coder_console.txt`,
`coder_web.txt`, `coder_django.txt`, `coder_repair.txt` (dalla 2ª iterazione),
`coder_tests.txt`. In modalità agentica la base è `coder_agentic.txt`.

**Contesto focalizzato.** Dalla 2ª iterazione in poi il coder non riceve tutto il
progetto: usa `get_focused_snapshot` per passare solo i file coinvolti negli errori o
citati dal feedback del reviewer (`_extract_error_file_paths`,
`_extract_reviewer_feedback_file_paths`), risparmiando token.

**Verifiche immediate.** Dopo la scrittura, il coder esegue subito
`validate_python_syntax` (compile-check) e `validate_framework_sanity`. Quest'ultima,
per i progetti Django, **avvia davvero** `manage.py migrate` e un `runserver` reale,
poi fa una GET sulla homepage: se risponde ≥500 o non parte, è un errore
(`app/tools/file_tools.py`). Gli esiti finiscono in `lint_results`.

- **Output:** `implementation_summary`, `lint_results`, `artifacts.generated_root`,
  `files_touched`, e incrementa `coding_iteration`.
- **Routing:** `route_after_coder` → `static_analysis` (se attivo), poi `test_writer`,
  altrimenti direttamente `reviewer`/`finalizer`.

## 6. Nodo `static_analysis` (deterministico)

- **File:** `app/analysis/static_analyzer.py` (`analyze_generated_project`), invocato
  come nodo in `builder.py`.
- Esegue controlli statici sul progetto generato incrociandoli col
  `benchmark_contract` (es. presenza di selettori/feature attesi). Restituisce
  `static_analysis_results` con `success`, `issues`, `summary`, `fix_hints`.
- Non usa LLM: è affidabile, veloce e a costo zero di token.

## 7. TestWriterAgent (`test_writer`)

- **File:** `app/agents/test_writer.py` · **Prompt:** `test_writer.txt`
- Prima esegue un **Django sanity check** (`manage.py check`); se fallisce, segnala
  subito `django_manage_check_failed` senza scrivere test.
- Altrimenti chiede al modello un payload JSON di file di test, li scrive sotto
  `generated_project/tests/`, li valida a livello di sintassi e infine **esegue
  `pytest`** su di essi (`TestTool.run_pytest_targets`). Se il modello non produce
  JSON valido, un `fallback_factory` genera smoke test generici.
- **Output:** `dynamic_test_results`, `test_status` (`passed`/`failed_bug`),
  `artifacts/dynamic_test_summary.md`.
- **Routing:** `route_after_dynamic_tests` → `browser_test_writer` se il progetto è
  *website*, altrimenti `reviewer`/`finalizer`; se il Django check è fallito, va
  direttamente a `reviewer`/`finalizer`.

## 8. BrowserTestWriterAgent (`browser_test_writer`)

- **File:** `app/agents/browser_test_writer.py` · **Prompt:** `browser_test_writer.txt`
- Attivo **solo per i progetti website**. Riusa la logica di parsing di
  `TestWriterAgent` ma scrive test **Selenium** sotto `generated_project/tests/browser/`
  e li esegue con pytest. Il prompt impone una *policy* precisa sui server di test
  (scegliere una porta libera con `socket.bind(('127.0.0.1', 0))`, mai hard-codare
  8000). Fallback: un test che verifica solo la disponibilità di Selenium/Chrome.
- **Output:** `browser_test_results`, `test_status`.
- **Routing:** `route_after_browser_tests` → `reviewer` o `finalizer`.

## 9. ReviewerAgent (`reviewer`)

- **File:** `app/agents/reviewer.py` · **Prompt:** `reviewer.txt` (+ moduli
  `reviewer_console/web/django/tests.txt`)
- **Due modalità operative** decise dallo stato:
  - `analysis_fix_advisor` — se ci sono errori di lint/analisi statica o validazione
    fallita: il reviewer si concentra sui file in errore e restituisce sempre
    `changes_requested`.
  - `quality_review` — revisione qualitativa "normale": approva o chiede modifiche via
    `parse_review_decision`.
- Riceve versioni **compattate** degli esiti dei test (`_compact_test_results`) e un
  *focused snapshot* del progetto (esclude `tests/**`). In modalità agentica ispeziona
  il progetto da solo con i tool **di sola lettura** (`READ_TOOLS`).
- **Guardia:** se le iterazioni di coding sono esaurite, salta la review e lascia lo
  stato invariato.
- **Output:** `reviewer_feedback`, `review_status`.
- **Routing:** `route_after_reviewer` → `coder` (se servono modifiche e c'è budget)
  oppure `finalizer`.

## 10. Nodo `finalizer` (deterministico)

- **File:** funzione `finalizer_node` in `builder.py`.
- Non usa LLM. Aggrega tutti gli esiti (lint, analisi statica, test dinamici,
  browser) e calcola un **technical status** (`passed`, `failed_bug`,
  `failed_architecture`, `failed_validation`) e un **`final_status`**
  (`completed` / `incomplete` / `running`). Scrive il report `artifacts/final_report.json`
  con requisiti, piano, riepilogo, esiti, iterazioni e tracce, poi segna il checkpoint
  come completato. Termina il grafo (`→ END`).

---

## Altri file in `app/agents/`

- **`single_agent.py`** — una variante "monolitica" a singolo agente (prompt
  `single_agent.txt`), alternativa alla pipeline multi-agente per confronti/baseline.
- **`review_decision.py`** — il parser della decisione binaria condiviso da planning
  reviewer e reviewer.

Per capire *come* questi agenti sono orchestrati (chi chiama chi e quando), vedi
[04_workflow.md](04_workflow.md).
