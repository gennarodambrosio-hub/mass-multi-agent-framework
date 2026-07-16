# 06 — Configuration

> 🌐 **English** · [🇮🇹 Italiano](../documentazione/06_configurazione.md)

All configuration lives in [`configs/`](../configs/) as YAML files. There are two types
of files: the **role→model mapping** (`models_*.yaml`) and the **system parameters**
(`system.yaml`).

## `configs/models_*.yaml` — which model for which role

Each file defines, under the `roles` key, a block per role. Example (excerpt from
[`configs/models_openrouter_qwen36plus.yaml`](../configs/models_openrouter_qwen36plus.yaml)):

```yaml
roles:
  coder:
    provider: openai_compatible          # which client to use
    model: qwen/qwen3.6-plus             # provider-side model id
    api_key_env: OPENROUTER_API_KEY      # env var with the key
    base_url: https://openrouter.ai/api/v1
    temperature: 0.0
    max_tokens: 16384
    provider_preferences:                 # extra options (forwarded as extra_body)
      allow_fallbacks: false
      require_parameters: true
    capabilities:
      supports_tools: true
      supports_json: true
      supports_system_prompt: true
      max_context: 1000000
```

The fields are loaded into `RoleModelConfig`
([`app/llm/model_config.py`](../app/llm/model_config.py)); any unrecognized key ends up in
the `extra` dictionary and is available to the client (e.g. `provider_preferences`,
`reasoning`, `request_timeout_seconds`, `fallback_model`).

**Expected roles** (mandatory for the graph): `requirement_analyzer`, `architect`,
`planning_reviewer`, `coder`, `reviewer`, `test_writer`. Additional roles used in
benchmarks/other: `parameter_solver`, `parameter_repairer`, `browser_test_writer` (if
absent, the graph reuses the `test_writer` client).

### Main fields

| Field | Meaning |
|---|---|
| `provider` | Client to use: `openai_compatible`, `gemini_native`, `mistral`, `mock`. |
| `model` | Provider-side model identifier. |
| `api_key_env` | Name of the environment variable that holds the key. |
| `base_url` | API endpoint (OpenRouter, local vLLM, etc.). |
| `temperature` | Sampling temperature (often `0.0` for deterministic roles). |
| `max_tokens` | Output budget; the `BaseAgent` can raise it if the response is truncated. |
| `capabilities.supports_json` | If true, the agents request output in JSON mode. |
| `capabilities.supports_tools` | If true, the role can use agentic tool-calling. |
| `capabilities.max_context` | Context window; used for the `max_tokens` clamp. |

## Mixture-of-models: different models per role

Since the mapping is **per role**, you can assign different models to the different
agents within the same run: for example a strong reasoning model for `architect` and a
code-specialized model for `coder`. Just change the blocks in the YAML file (see the
`configs/models_mix_*.yaml` examples).

> ⚠️ **The "global model" trap.** The benchmark interface lets you set a *global model*
> that, if set, **overrides the `model` field of all roles** when generating the session
> config (see `ConfigManager.write_session_models_config`). If you really want a per-role
> mixture-of-models, **leave the global model empty**, otherwise it cancels your per-role
> choices.

## `configs/system.yaml` — the iteration limits

```yaml
max_planning_iterations: 2
max_coding_iterations: 4
max_global_iterations: 4
```

Loaded into `SystemConfig`. It controls the three loops described in
[04_workflow.md](04_workflow.md). Raising them increases potential quality but also time
and cost.

## The API keys (`.env`)

The keys are not in the config files but in a `.env` file (git-ignored) at the root,
referenced by the configs through `api_key_env`. Two ways to set them:

- **From the UI:** the **🔑 Your API keys** section saves `OPENROUTER_API_KEY` and
  `HF_TOKEN` in the `.env` (`app/ui_backend/user_keys.py`). At startup the UI loads the
  keys into the environment without overwriting those already exported from the shell.
- **By hand:** create the `.env` file:
  ```env
  OPENROUTER_API_KEY=...
  HF_TOKEN=...
  ```

The keys for local models (vLLM on HPC) usually do not require a real token and stay in
their respective `configs/models_local_*.yaml`.

## Per-session generated configs

When you launch a benchmark from the UI, `ConfigManager` **materializes** a session
config from the base file + your choices (global model, per-role overrides):
`session_dir/models_config.generated.yaml`. It also writes a
`benchmark_runner_config.yaml` with all the run parameters (level, mode, project ids,
flags). This makes each session **reproducible** and inspectable.

## Available configuration files

`configs/` contains many ready-made presets, including:

- `models_openrouter_*.yaml` — models via OpenRouter (Qwen, GPT, Gemma, MiniMax…).
- `models_local_*.yaml` — local vLLM/SGLang endpoints on HPC.
- `models_nvidia_*.yaml`, `models_hf_*.yaml`, `models_fireworks_*.yaml` — other providers.
- `models_mix_*.yaml` — per-role mixture-of-models examples.
- `projecteval_example.yaml` — example parameters for the ProjectEval runner.
- `system.yaml` — iteration limits.
