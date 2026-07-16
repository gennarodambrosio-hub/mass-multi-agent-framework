# 09 — Extending the system

> 🌐 **English** · [🇮🇹 Italiano](../documentazione/09_estendere.md)

Practical recipes for whoever takes over the project. The general rule: **changing
behavior without touching code is done in `configs/` and `prompts/`**; adding new
capabilities is done in `app/`.

## Changing the models (no code)

Edit or create a `configs/models_*.yaml` file and assign the desired model to each role
(see [06_configuration.md](06_configuration.md)). For a **mixture-of-models** use
different models per role and **leave the "global model" empty** in the UI.

## Adding a new LLM provider

Only needed if the provider is **not** OpenAI-compatible (otherwise `base_url` +
`provider: openai_compatible` is enough).

1. Create `app/llm/providers/my_client.py` with a class that inherits from
   `BaseLLMClient` and implements `generate(...)`, returning a normalized `ModelResponse`
   (`text`, `finish_reason`, `usage`, optional `tool_calls`).
2. Register it in `LLMRegistry.__init__` (`app/llm/registry.py`):
   `'my_provider': MyClient`.
3. Use `provider: my_provider` in the role's config file.

Take `GeminiNativeClient` as a minimal example and `OpenAICompatibleClient` as a complete
one (retry, timeout, tool-calling).

## Modifying an agent's prompt

The system prompts are text files in [`app/prompts/`](../app/prompts/). Editing them is
the most direct way to change a role's behavior without touching Python. Remember the
**modular prompts**: `coder.txt` and `reviewer.txt` are concatenated with project-type
specific modules (`*_console.txt`, `*_web.txt`, `*_django.txt`, `coder_repair.txt`,
`*_tests.txt`), selected in `CoderAgent._select_prompt_modules` /
`ReviewerAgent._load_prompt_for_state`.

## Adding an agent / node to the graph

1. Create `app/agents/my_agent.py` with a class that inherits from `BaseAgent` and
   implements `run(state) -> update` (use `generate_text_with_trace` or `run_tool_loop`).
   Create the prompt in `app/prompts/my_agent.txt`.
2. In `app/graph/builder.py`: instantiate the agent in `build_workflow`, add it to the
   `nodes` dictionary, and wire the edges (`add_edge` / `add_conditional_edges`).
3. If a dedicated model role is needed, add it to `configs/models_*.yaml` (and, if it is
   mandatory, to `REQUIRED_WORKFLOW_ROLES` in `app/llm/factory.py`).
4. If you add state fields, declare them in `GraphState` (`app/graph/state.py`) and
   initialize them in `build_initial_state`.

## Adding an agentic tool

The tools for the ReAct loop are defined in
[`app/tools/agent_tools.py`](../app/tools/agent_tools.py) (`build_tool_registry`). To add
one: define a handler `(args: dict) -> str` (that returns JSON and does not raise) and
register it with `AgentTool(name, description, parameters, handler)`. Then include its
name in the `tool_names` list passed to `run_tool_loop` by the agent. Enable agentic mode
with the `use_agentic_tools` state flag.

## Changing the iteration limits

Edit `configs/system.yaml` (`max_planning_iterations`, `max_coding_iterations`,
`max_global_iterations`). Higher values = more potential quality but more time/cost.

## Enabling/disabling the checks

Through the state flags (settable via `initial_overrides` or the benchmark config):
`run_static_analysis`, `run_dynamic_analysis`, `skip_internal_tests`,
`use_agentic_tools`. See [04_workflow.md](04_workflow.md).

## Adding a page to the UI

Create `pages/N_PageName.py` (Streamlit numbers and orders them automatically). Reuse the
backend in `app/ui_backend/` (`SessionManager`, `ConfigManager`, `AgentRunner`,
`BenchmarkRunner`) instead of reimplementing the logic.
