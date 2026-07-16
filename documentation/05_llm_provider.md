# 05 — LLM layer & providers

> 🌐 **English** · [🇮🇹 Italiano](../documentazione/05_llm_provider.md)

This layer ([`app/llm/`](../app/llm/)) is what makes MASS **model-agnostic**: the
agents do not know which model or provider they are using, they only talk to an abstract
interface.

## The contract: `BaseLLMClient`

Defined in [`app/llm/base_client.py`](../app/llm/base_client.py). All concrete clients
implement a single method:

```python
def generate(self, messages, tools=None, response_format=None,
             temperature=None, max_tokens=None, **kwargs) -> ModelResponse
```

The normalized data structures (the same for every provider) are:

- **`ChatMessage`** — `role`, `content`, and optionally `tool_calls`, `tool_call_id`,
  `name` (for tool-calling).
- **`ModelResponse`** — `text`, `raw`, `tool_calls`, `finish_reason`, `usage`, `model`,
  `extra`. It is what `BaseAgent` receives and interprets (including the `finish_reason`
  for `max_tokens` escalation).
- **`ModelCapabilities`** — `supports_tools`, `supports_json`, `supports_system_prompt`,
  `max_context`. Populated from the config and used by the agents to decide behavior
  (e.g. enabling `response_format=json_object`).

## The registry and the factory

- **`LLMRegistry`** ([`app/llm/registry.py`](../app/llm/registry.py)) maps the
  **provider** name to the concrete client class:

  | `provider` | Class | Use |
  |---|---|---|
  | `openai_compatible` | `OpenAICompatibleClient` | OpenRouter, local vLLM/SGLang endpoints, any OpenAI-compatible API |
  | `gemini_native` | `GeminiNativeClient` | Native Google Gemini API |
  | `mistral` | `MistralClient` | Mistral API |
  | `mock` | `MockLLMClient` | Deterministic offline client (no API) |

- **`create_llm_registry(model_configs)`** ([`app/llm/factory.py`](../app/llm/factory.py))
  builds a client instance **for each role** defined in the config. It verifies that the
  mandatory roles (`REQUIRED_WORKFLOW_ROLES`: requirement_analyzer, architect,
  planning_reviewer, coder, reviewer, test_writer) are present, otherwise it raises a
  clear error.

## The main client: `OpenAICompatibleClient`

It is the client used almost always (OpenRouter and local vLLM are both
OpenAI-compatible). It lives in
[`app/llm/providers/openai_compatible_client.py`](../app/llm/providers/openai_compatible_client.py)
and does a lot of robustness work:

- **Authentication:** reads the key from the environment variable indicated by
  `api_key_env` (e.g. `OPENROUTER_API_KEY`); explicit error if it is missing.
- **Smart retries** (`_create_completion_with_fallback`): handles timeouts, rate limits
  (429, respecting `Retry-After`/`x-ratelimit-reset`), 504s, and other server errors with
  exponential backoff and jitter. It can switch to a `fallback_model`.
- **Hard wall-clock timeout** via `SIGALRM` (on the main thread, non-Windows) so as not
  to hang on a stuck provider.
- **`response_format`:** forwards the JSON-mode request when the agent asks for it
  (removing the internal `mime_type` field).
- **`extra_body`:** forwards `provider_preferences`, `reasoning`, and other extra
  parameters defined in the config (useful for OpenRouter and for *reasoning* models).
- **Reasoning cleanup:** removes the `<think>…</think>` blocks that some local servers put
  in the content (`_strip_reasoning_content`).
- **Clamp:** limits `max_tokens` to the declared `max_context`.

Extra parameters recognized (from the config role's `extra` block):
`request_timeout_seconds`, `hard_timeout_seconds`, `max_attempts`, `fallback_model`,
`provider_preferences`, `reasoning`, `extra_body`.

## The other providers

- **`GeminiNativeClient`** — uses the `google-genai` SDK for the native Gemini API.
- **`MistralClient`** — a minimal stub for the Mistral API.
- **`MockLLMClient`** — generates **deterministic** per-role responses without calling any
  API. It is the fallback that keeps the system runnable "empty" (useful for testing,
  offline development, and understanding the pipeline without spending tokens). It is
  enabled by assigning `provider: mock` to a role.

## How to plug in a new model

In most cases **no code is needed**: if the model is reachable through an
OpenAI-compatible API, a YAML file in `configs/` is enough (see
[06_configuration.md](06_configuration.md)). You only need to write a new client for a
provider with a different protocol; in that case:

1. create a class that inherits from `BaseLLMClient` and implements `generate(...)`,
   returning a normalized `ModelResponse`;
2. register it in `LLMRegistry.__init__` with a provider name;
3. use that name in the `provider` field of the role config.

Practical details in [09_extending.md](09_extending.md).
