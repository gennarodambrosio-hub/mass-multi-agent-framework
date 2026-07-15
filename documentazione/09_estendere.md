# 09 — Come estendere il sistema

Ricette pratiche per chi eredita il progetto. La regola generale: **cambiare
comportamento senza toccare il codice si fa nei `configs/` e nei `prompts/`**;
aggiungere capacità nuove si fa in `app/`.

## Cambiare i modelli (nessun codice)

Modifica o crea un file `configs/models_*.yaml` e assegna il modello desiderato a ogni
ruolo (vedi [06_configurazione.md](06_configurazione.md)). Per una **mixture-of-models**
usa modelli diversi per ruolo e **lascia vuoto il "global model"** nella UI.

## Aggiungere un provider LLM nuovo

Serve solo se il provider **non** è OpenAI-compatible (altrimenti basta `base_url` +
`provider: openai_compatible`).

1. Crea `app/llm/providers/mio_client.py` con una classe che eredita da
   `BaseLLMClient` e implementa `generate(...)` restituendo un `ModelResponse`
   normalizzato (`text`, `finish_reason`, `usage`, eventuali `tool_calls`).
2. Registrala in `LLMRegistry.__init__` (`app/llm/registry.py`):
   `'mio_provider': MioClient`.
3. Usa `provider: mio_provider` nel file di config del ruolo.

Prendi `GeminiNativeClient` come esempio minimale e `OpenAICompatibleClient` come
esempio completo (retry, timeout, tool-calling).

## Modificare il prompt di un agente

I system prompt sono file di testo in [`app/prompts/`](../app/prompts/). Modificarli
è il modo più diretto per cambiare il comportamento di un ruolo, senza toccare Python.
Ricorda i **prompt modulari**: `coder.txt` e `reviewer.txt` vengono concatenati con
moduli specifici per tipo di progetto (`*_console.txt`, `*_web.txt`, `*_django.txt`,
`coder_repair.txt`, `*_tests.txt`), selezionati in
`CoderAgent._select_prompt_modules` / `ReviewerAgent._load_prompt_for_state`.

## Aggiungere un agente / nodo al grafo

1. Crea `app/agents/mio_agente.py` con una classe che eredita da `BaseAgent` e
   implementa `run(state) -> update` (usa `generate_text_with_trace` o
   `run_tool_loop`). Crea il prompt in `app/prompts/mio_agente.txt`.
2. In `app/graph/builder.py`: istanzia l'agente in `build_workflow`, aggiungilo al
   dizionario `nodes`, e collega gli archi (`add_edge` / `add_conditional_edges`).
3. Se serve un ruolo di modello dedicato, aggiungilo ai `configs/models_*.yaml` (e,
   se è obbligatorio, a `REQUIRED_WORKFLOW_ROLES` in `app/llm/factory.py`).
4. Se aggiungi campi di stato, dichiarali in `GraphState` (`app/graph/state.py`) e
   inizializzali in `build_initial_state`.

## Aggiungere un tool agentico

I tool per il loop ReAct sono definiti in
[`app/tools/agent_tools.py`](../app/tools/agent_tools.py) (`build_tool_registry`).
Per aggiungerne uno: definisci un handler `(args: dict) -> str` (che ritorna JSON e
non solleva) e registralo con `AgentTool(name, description, parameters, handler)`.
Poi includi il suo nome nella lista `tool_names` passata a `run_tool_loop`
dall'agente. Attiva la modalità agentica con il flag di stato `use_agentic_tools`.

## Cambiare i limiti di iterazione

Modifica `configs/system.yaml` (`max_planning_iterations`, `max_coding_iterations`,
`max_global_iterations`). Valori più alti = più qualità potenziale ma più tempo/costo.

## Attivare/disattivare le verifiche

Dai flag di stato (impostabili via `initial_overrides` o dalla config di benchmark):
`run_static_analysis`, `run_dynamic_analysis`, `skip_internal_tests`,
`use_agentic_tools`. Vedi [04_workflow.md](04_workflow.md).

## Aggiungere una pagina alla UI

Crea `pages/N_NomePagina.py` (Streamlit numera e ordina in automatico). Riusa il
backend in `app/ui_backend/` (`SessionManager`, `ConfigManager`, `AgentRunner`,
`BenchmarkRunner`) invece di reimplementare la logica.
