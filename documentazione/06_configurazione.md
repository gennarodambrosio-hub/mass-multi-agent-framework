# 06 — Configurazione

Tutta la configurazione vive in [`configs/`](../configs/) come file YAML. Ci sono due
tipi di file: la **mappatura ruolo→modello** (`models_*.yaml`) e i **parametri di
sistema** (`system.yaml`).

## `configs/models_*.yaml` — quale modello per quale ruolo

Ogni file definisce, sotto la chiave `roles`, un blocco per ruolo. Esempio (estratto
da [`configs/models_openrouter_qwen36plus.yaml`](../configs/models_openrouter_qwen36plus.yaml)):

```yaml
roles:
  coder:
    provider: openai_compatible          # quale client usare
    model: qwen/qwen3.6-plus             # id del modello lato provider
    api_key_env: OPENROUTER_API_KEY      # env var con la chiave
    base_url: https://openrouter.ai/api/v1
    temperature: 0.0
    max_tokens: 16384
    provider_preferences:                 # opzioni extra (inoltrate come extra_body)
      allow_fallbacks: false
      require_parameters: true
    capabilities:
      supports_tools: true
      supports_json: true
      supports_system_prompt: true
      max_context: 1000000
```

I campi vengono caricati in `RoleModelConfig`
([`app/llm/model_config.py`](../app/llm/model_config.py)); qualsiasi chiave non
riconosciuta finisce nel dizionario `extra` ed è disponibile al client (es.
`provider_preferences`, `reasoning`, `request_timeout_seconds`, `fallback_model`).

**Ruoli attesi** (obbligatori per il grafo): `requirement_analyzer`, `architect`,
`planning_reviewer`, `coder`, `reviewer`, `test_writer`. Ruoli aggiuntivi usati in
benchmark/altro: `parameter_solver`, `parameter_repairer`, `browser_test_writer`
(se assente, il grafo riusa il client di `test_writer`).

### Campi principali

| Campo | Significato |
|---|---|
| `provider` | Client da usare: `openai_compatible`, `gemini_native`, `mistral`, `mock`. |
| `model` | Identificatore del modello lato provider. |
| `api_key_env` | Nome della variabile d'ambiente che contiene la chiave. |
| `base_url` | Endpoint API (OpenRouter, vLLM locale, ecc.). |
| `temperature` | Temperatura di campionamento (spesso `0.0` per i ruoli deterministici). |
| `max_tokens` | Budget di output; il `BaseAgent` può alzarlo se la risposta si tronca. |
| `capabilities.supports_json` | Se vero, gli agenti chiedono output in JSON mode. |
| `capabilities.supports_tools` | Se vero, il ruolo può usare il tool-calling agentico. |
| `capabilities.max_context` | Finestra di contesto; usata per il clamp di `max_tokens`. |

## Mixture-of-models: modelli diversi per ruolo

Poiché la mappatura è **per ruolo**, puoi assegnare modelli diversi ai diversi
agenti nello stesso run: per esempio un modello forte di reasoning per `architect` e
un modello specializzato in codice per `coder`. Basta cambiare i blocchi nel file
YAML (vedi gli esempi `configs/models_mix_*.yaml`).

> ⚠️ **Tranello del "global model".** L'interfaccia di benchmark permette di impostare
> un *global model* che, se valorizzato, **sovrascrive il campo `model` di tutti i
> ruoli** al momento di generare la config di sessione (vedi
> `ConfigManager.write_session_models_config`). Se vuoi davvero una mixture-of-models
> per-ruolo, **lascia vuoto il global model**, altrimenti annulla le tue scelte
> per-ruolo.

## `configs/system.yaml` — i limiti di iterazione

```yaml
max_planning_iterations: 2
max_coding_iterations: 4
max_global_iterations: 4
```

Caricato in `SystemConfig`. Controlla i tre loop descritti in
[04_workflow.md](04_workflow.md). Alzarli aumenta la qualità potenziale ma anche
tempi e costi.

## Le chiavi API (`.env`)

Le chiavi non stanno nei file di config ma in un file `.env` (gitignorato) nella root,
riferito dai config tramite `api_key_env`. Due modi per impostarle:

- **Da UI:** la sezione **🔑 Le tue chiavi API** salva `OPENROUTER_API_KEY` e
  `HF_TOKEN` nel `.env` (`app/ui_backend/user_keys.py`). All'avvio la UI carica le
  chiavi nell'ambiente senza sovrascrivere quelle già esportate dalla shell.
- **A mano:** crea il file `.env`:
  ```env
  OPENROUTER_API_KEY=...
  HF_TOKEN=...
  ```

Le chiavi dei modelli locali (vLLM su HPC) di norma non richiedono un token reale e
restano nei rispettivi `configs/models_local_*.yaml`.

## Config generate per sessione

Quando lanci un benchmark dalla UI, `ConfigManager` **materializza** una config di
sessione a partire dal file base + le tue scelte (global model, override per-ruolo):
`session_dir/models_config.generated.yaml`. Inoltre scrive un
`benchmark_runner_config.yaml` con tutti i parametri della run (livello, modalità, id
progetti, flag). Questo rende ogni sessione **riproducibile** e ispezionabile.

## File di configurazione disponibili

`configs/` contiene molti preset già pronti, tra cui:

- `models_openrouter_*.yaml` — modelli via OpenRouter (Qwen, GPT, Gemma, MiniMax…).
- `models_local_*.yaml` — endpoint vLLM/SGLang locali su HPC.
- `models_nvidia_*.yaml`, `models_hf_*.yaml`, `models_fireworks_*.yaml` — altri provider.
- `models_mix_*.yaml` — esempi di mixture-of-models per-ruolo.
- `projecteval_example.yaml` — esempio di parametri per il runner ProjectEval.
- `system.yaml` — limiti di iterazione.
