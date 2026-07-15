# 05 — Layer LLM e provider

Questo strato ([`app/llm/`](../app/llm/)) è ciò che rende MASS **model-agnostic**:
gli agenti non sanno quale modello o provider stanno usando, parlano solo con
un'interfaccia astratta.

## Il contratto: `BaseLLMClient`

Definito in [`app/llm/base_client.py`](../app/llm/base_client.py). Tutti i client
concreti implementano un solo metodo:

```python
def generate(self, messages, tools=None, response_format=None,
             temperature=None, max_tokens=None, **kwargs) -> ModelResponse
```

Le strutture dati normalizzate (uguali per tutti i provider) sono:

- **`ChatMessage`** — `role`, `content`, e opzionalmente `tool_calls`,
  `tool_call_id`, `name` (per il tool-calling).
- **`ModelResponse`** — `text`, `raw`, `tool_calls`, `finish_reason`, `usage`,
  `model`, `extra`. È ciò che `BaseAgent` riceve e interpreta (incluso il
  `finish_reason` per l'escalation di `max_tokens`).
- **`ModelCapabilities`** — `supports_tools`, `supports_json`,
  `supports_system_prompt`, `max_context`. Popolate dalla config e usate dagli
  agenti per decidere il comportamento (es. attivare `response_format=json_object`).

## Il registry e la factory

- **`LLMRegistry`** ([`app/llm/registry.py`](../app/llm/registry.py)) mappa il nome
  del **provider** alla classe client concreta:

  | `provider` | Classe | Uso |
  |---|---|---|
  | `openai_compatible` | `OpenAICompatibleClient` | OpenRouter, endpoint vLLM/SGLang locali, qualsiasi API OpenAI-compatible |
  | `gemini_native` | `GeminiNativeClient` | API native Google Gemini |
  | `mistral` | `MistralClient` | API Mistral |
  | `mock` | `MockLLMClient` | Client deterministico offline (nessuna API) |

- **`create_llm_registry(model_configs)`** ([`app/llm/factory.py`](../app/llm/factory.py))
  costruisce un'istanza di client **per ogni ruolo** definito in config. Verifica che
  i ruoli obbligatori (`REQUIRED_WORKFLOW_ROLES`: requirement_analyzer, architect,
  planning_reviewer, coder, reviewer, test_writer) siano presenti, altrimenti solleva
  un errore chiaro.

## Il client principale: `OpenAICompatibleClient`

È il client usato praticamente sempre (OpenRouter e vLLM locali sono entrambi
OpenAI-compatible). Vive in
[`app/llm/providers/openai_compatible_client.py`](../app/llm/providers/openai_compatible_client.py)
e fa molto lavoro di robustezza:

- **Autenticazione:** legge la chiave dalla variabile d'ambiente indicata da
  `api_key_env` (es. `OPENROUTER_API_KEY`); errore esplicito se manca.
- **Retry intelligenti** (`_create_completion_with_fallback`): gestisce timeout,
  rate limit (429, rispettando `Retry-After`/`x-ratelimit-reset`), 504 e altri errori
  server con backoff esponenziale e jitter. Può passare a un `fallback_model`.
- **Hard timeout** wall-clock via `SIGALRM` (su thread principale, non-Windows) per
  non restare appesi su un provider bloccato.
- **`response_format`:** inoltra la richiesta di JSON mode quando l'agente lo chiede
  (rimuovendo il campo interno `mime_type`).
- **`extra_body`:** inoltra `provider_preferences`, `reasoning` e altri parametri
  extra definiti in config (utile per OpenRouter e per i modelli *reasoning*).
- **Pulizia reasoning:** rimuove i blocchi `<think>…</think>` che alcuni server
  locali mettono nel contenuto (`_strip_reasoning_content`).
- **Clamp:** limita `max_tokens` al `max_context` dichiarato.

Parametri extra riconosciuti (dal blocco `extra` della config di ruolo):
`request_timeout_seconds`, `hard_timeout_seconds`, `max_attempts`, `fallback_model`,
`provider_preferences`, `reasoning`, `extra_body`.

## Gli altri provider

- **`GeminiNativeClient`** — usa l'SDK `google-genai` per le API native Gemini.
- **`MistralClient`** — stub minimale per le API Mistral.
- **`MockLLMClient`** — genera risposte **deterministiche** per ruolo senza chiamare
  nessuna API. È il fallback che tiene il sistema eseguibile "a vuoto" (utile per
  test, sviluppo offline e per capire la pipeline senza spendere token). Si attiva
  assegnando `provider: mock` a un ruolo.

## Come collegare un nuovo modello

Nella maggior parte dei casi **non serve scrivere codice**: se il modello è
raggiungibile via API OpenAI-compatible, basta un file YAML in `configs/` (vedi
[06_configurazione.md](06_configurazione.md)). Devi scrivere un client nuovo solo per
un provider con un protocollo diverso; in quel caso:

1. crea una classe che eredita da `BaseLLMClient` e implementa `generate(...)`
   restituendo un `ModelResponse` normalizzato;
2. registrala in `LLMRegistry.__init__` con un nome di provider;
3. usa quel nome nel campo `provider` della config di ruolo.

Dettaglio pratico in [09_estendere.md](09_estendere.md).
