# 04 — Workflow e orchestrazione

Questa sezione spiega **come** il grafo tiene insieme gli agenti: l'ordine di
esecuzione, le decisioni di routing, i loop e la ripartenza. Il codice di riferimento
è [`app/graph/builder.py`](../app/graph/builder.py),
[`app/graph/routing.py`](../app/graph/routing.py) e
[`app/workflow.py`](../app/workflow.py).

## Bootstrap: `run_workflow`

`run_workflow(...)` (in `app/workflow.py`) è il punto d'ingresso di ogni esecuzione,
sia da CLI che da UI. Fa, nell'ordine:

1. **Carica le configurazioni:** `load_model_configs(models_config_path)` e
   `load_system_config(system_config_path)`.
2. **Costruisce il registry LLM:** `create_llm_registry(models_config)` → un client
   per ogni ruolo (vedi [05_llm_provider.md](05_llm_provider.md)).
3. **Prepara lo stato iniziale** con `build_initial_state(...)`, oppure lo
   **ripristina da checkpoint** se `resume_from_checkpoint=True` (imposta
   `start_node = resume_node` e ripristina lo snapshot del workspace).
4. **Applica gli override** eventuali (`initial_overrides`), tra cui `event_callback`
   per lo streaming degli eventi verso la UI.
5. **Compila e invoca il grafo:** `build_workflow(...).invoke(initial_state)`.

Restituisce lo stato finale, da cui l'entrypoint estrae `final_status`,
`implementation_summary`, `test_results`, `final_output_path`.

## Sequenza tipica di una run

```
requirement_analyzer   → formalizza i requisiti
benchmark_contract     → (solo benchmark) deriva il contratto di selettori/feature
architect              → produce il piano
  ⇄ planning_reviewer  → approva o rimanda (max 2 iterazioni)
coder                  → scrive generated_project/  (+ lint + sanity Django)
static_analysis        → controlli deterministici sul progetto
test_writer            → scrive ed esegue pytest
browser_test_writer    → (solo website) scrive ed esegue Selenium
reviewer               → revisione qualitativa / advisor sui fix
  ⇄ coder              → cicli di correzione (max 4 iterazioni)
finalizer              → report finale + stato
END
```

## Le funzioni di routing in dettaglio

Le funzioni di routing ricevono lo stato e restituiscono la **chiave del ramo**
successivo. Sono la vera "logica di controllo" del sistema.

| Funzione | Dove | Decisione |
|---|---|---|
| `route_after_architect` | `routing.py` | Se `planning_iteration >= max_planning_iterations` → `coder`; altrimenti `planning_reviewer`. |
| `route_after_planning_review` | `routing.py` | `coder` se `review_status == "approved"`; altrimenti `architect`. |
| `route_after_coder` | `builder.py` | `static_analysis` se `run_static_analysis`; poi `test_writer` se `run_dynamic_analysis`; altrimenti `reviewer` o `finalizer` (se budget coding esaurito). |
| `route_after_static_analysis` | `builder.py` | `test_writer` se `run_dynamic_analysis`; altrimenti `reviewer`/`finalizer`. |
| `route_after_dynamic_tests` | `builder.py` | Se il Django check è fallito → `reviewer`/`finalizer`; se progetto *website* → `browser_test_writer`; altrimenti `reviewer`/`finalizer`. |
| `route_after_browser_tests` | `builder.py` | `reviewer` se c'è budget, altrimenti `finalizer`. |
| `route_after_reviewer` | `routing.py` | `end` (→`finalizer`) se approvato o budget coding esaurito; altrimenti `coder`. |

Il predicato comune `_coding_iterations_exhausted(state)` verifica
`coding_iteration >= max_coding_iterations`: quando è vero, i rami "torna al coder"
diventano "vai al finalizer", evitando cicli infiniti.

## I flag di comportamento

Alcune chiavi dello stato modulano il percorso senza cambiare il grafo:

| Flag | Effetto |
|---|---|
| `run_static_analysis` | Se falso, salta il nodo `static_analysis`. |
| `run_dynamic_analysis` | Se falso, salta `test_writer` (e quindi i browser test). |
| `skip_internal_tests` | Nei benchmark con valutazione esterna, i test interni non pesano sullo stato finale. |
| `use_agentic_tools` | Attiva il loop ReAct con tool-calling in `coder` e `reviewer`. |

## I checkpoint (ripartenza)

Ogni nodo è avvolto da `_checkpointed_node`, che prima di eseguire salva:

- uno **snapshot del workspace** (`prepare_pre_node_snapshot`), per poter tornare allo
  stato dei file prima di quel nodo;
- un **checkpoint dello stato** (`save_checkpoint`) con `current_node`, `resume_node`,
  `last_completed_node` e `status`.

Se una run si interrompe (crash, timeout, chiusura), rilanciandola con
`resume_from_checkpoint=True` il sistema riprende dal nodo giusto senza rifare tutto.
`_infer_last_completed_node` ricostruisce da dove ripartire in base allo stato
osservato. Il `coder` salva inoltre uno storico del codice per iterazione
(`record_code_history`), utile per confrontare i tentativi.

## Osservabilità

Durante l'esecuzione ogni agente emette **eventi** (`emit_agent_event` in
`app/observability/events.py`): `start`, `prompt`, `output`, `tool`, `end`, `error`.
Nella UI questi eventi vengono trasmessi in tempo reale (tramite `event_callback` e
una coda thread-safe, vedi `app/ui_backend/agent_runner.py`) e mostrati nella timeline
della chat. Inoltre ogni chiamata LLM salva un **transcript** su disco
(`workspace/artifacts/agent_transcripts/`) e una **trace** nello stato, così una run è
completamente ispezionabile a posteriori.

## Output di una run

Al termine, nel workspace trovi:

- `artifacts/final_report.json` — il report riassuntivo (stato, iterazioni, esiti, tracce).
- `artifacts/implementation_summary.md` — il riepilogo dell'ultima passata di coding.
- `artifacts/benchmark_contract.json` — (nei benchmark) il contratto derivato.
- `artifacts/agent_transcripts/` — i prompt e le risposte di ogni chiamata LLM.
- `generated_project/` — il progetto software effettivamente generato.
