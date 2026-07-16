# 03 — The agents

> 🌐 **English** · [🇮🇹 Italiano](../documentazione/03_agenti.md)

Each agent is a class in [`app/agents/`](../app/agents/) that inherits from
**`BaseAgent`** ([`app/agents/base_agent.py`](../app/agents/base_agent.py)) and
implements the `run(state) -> state_update` method. The system prompt of each is a
text file in [`app/prompts/`](../app/prompts/); the model used is decided by the
role of the same name in `configs/models_*.yaml`.

## `BaseAgent`: the shared engine

`BaseAgent` provides all agents with:

- **`generate_text_with_trace(...)`** — an LLM call that emits observability events
  (`start`/`prompt`/`output`/`end`), saves a JSON *transcript* (prompt + response) in
  `workspace/artifacts/agent_transcripts/`, and produces a *trace* (provider, model,
  duration, `finish_reason`, token usage).
- **`_invoke_model(...)`** — the single model call with **two robustness mechanisms**:
  retry on empty/too-short responses, and **`max_tokens` escalation** when the response
  is truncated (`finish_reason = MAX_TOKENS`/`LENGTH`). The budget grows by a factor of
  `1.6` up to `MAX_TOKENS_MAX_ESCALATIONS` (3) or the model's `max_context`, with a
  short backoff. *(This replaces the old "sleep 120s and repeat identically" behavior
  described in some historical cards no longer included in the delivery.)*
- **`generate_parsed_payload_with_retries(...)`** — generates, *parses* (e.g. JSON),
  and retries with corrective instructions if parsing fails, with an optional
  `fallback_factory` as a safety net.
- **`run_tool_loop(...)`** — the **ReAct agentic loop**: the model calls tools
  (function-calling) until it produces a final answer. Used only when the
  `use_agentic_tools` state flag is active (see coder and reviewer). It includes
  context compaction (eliding stale tool results) to avoid blowing up the window.

The roles mapped to models are defined by the config; the required roles are listed in
`app/llm/factory.py` (`REQUIRED_WORKFLOW_ROLES`).

---

## Quick overview

| Agent | Role (config) | LLM? | Prompt | Tools |
|---|---|---|---|---|
| RequirementAnalyzerAgent | `requirement_analyzer` | ✅ | `requirement_analyzer.txt` | — |
| BenchmarkContractAgent | *(uses the `requirement_analyzer` client)* | ❌ deterministic | `benchmark_contract.txt` | — |
| ArchitectAgent | `architect` | ✅ | `architect.txt` | — |
| PlanningReviewerAgent | `planning_reviewer` | ✅ | `planning_reviewer.txt` | — |
| CoderAgent | `coder` | ✅ | `coder.txt` (+ modules) | FileTool, (TestTool in agentic) |
| *static_analysis* (node) | — | ❌ deterministic | — | `analyze_generated_project` |
| TestWriterAgent | `test_writer` | ✅ | `test_writer.txt` | FileTool + TestTool (pytest) |
| BrowserTestWriterAgent | `browser_test_writer` *(fallback `test_writer`)* | ✅ | `browser_test_writer.txt` | FileTool + TestTool (Selenium) |
| ReviewerAgent | `reviewer` | ✅ | `reviewer.txt` (+ modules) | FileTool **read-only** |
| *finalizer* (node) | — | ❌ deterministic | — | — |

---

## 1. RequirementAnalyzerAgent (`requirement_analyzer`)

- **File:** `app/agents/requirement_analyzer.py` · **Prompt:** `requirement_analyzer.txt`
- **Input (context):** `user_task`, `workspace`, and the benchmark metadata (excluding
  testcode/checklist/skeleton to avoid bloating the prompt).
- **Output (state):** `requirements` (formalized text) and a standard
  `code_generation_request` for the later stages.
- **Note:** it is the graph's **entry node**; it always passes to `benchmark_contract`.

## 2. BenchmarkContractAgent (deterministic)

- **File:** `app/agents/benchmark_contract.py` · **Logic:** `app/benchmark/contract.py`
- **Not an LLM.** If `benchmark_name == "projecteval"`, it builds a **contract**
  (`build_benchmark_contract`) from the project type, stack, testcode, and benchmark
  checklist: in practice the set of **expected selectors/IDs/features** the code must
  satisfy. It also produces a *compact* version (`benchmark_contract_compact`) to inject
  into the other agents' prompts.
- **Output (state):** `benchmark_contract`, `benchmark_contract_compact`; saves
  `artifacts/benchmark_contract.json`.
- Outside benchmarks, it returns an empty contract and does nothing.

## 3. ArchitectAgent (`architect`)

- **File:** `app/agents/architect.py` · **Prompt:** `architect.txt`
- **Input:** `user_task`, `requirements`, `planning_feedback` (from previous rounds),
  iteration number, and compact contract.
- **Output:** `architecture_plan` and increments `planning_iteration`.
- **Routing:** `route_after_architect` → if planning iterations are exhausted it goes
  straight to the `coder`, otherwise to the `planning_reviewer`.

## 4. PlanningReviewerAgent (`planning_reviewer`)

- **File:** `app/agents/planning_reviewer.py` · **Prompt:** `planning_reviewer.txt`
- **Input:** `requirements`, `architecture_plan`, iteration, compact contract.
- **Output:** `planning_feedback` and `review_status` (`approved` / `needs_revision`).
  The binary decision is extracted by `parse_review_decision`
  (`app/agents/review_decision.py`): it looks at the first line of the response and
  searches for the keywords *"approved"* / *"changes requested"*.
- **Routing:** `route_after_planning_review` → `coder` if approved, otherwise back to
  `architect` (planning loop).

## 5. CoderAgent (`coder`)

The "workhorse": it generates and repairs the project files under
`generated_project/`. It is the most complex agent (`app/agents/coder.py`).

**Two modes:**

- **Standard (default).** The model returns **a single JSON object**
  `{ "summary", "files": [{path, content}], "delete_paths": [...] }`. The payload is
  validated and repaired (`_parse_payload`, with `_repair_common_json_issues` for the
  typical JSON errors), then written to disk with `FileTool`.
- **Agentic** (if `use_agentic_tools` is active). The model **calls the tools**
  (`read_file`, `write_file`, `grep`, `validate_python`, `run_pytest`, `django_check`,
  …) in a ReAct loop (`run_tool_loop`), building/repairing the project step by step.

**Modular prompts.** Besides `coder.txt`, specific modules are concatenated based on the
project type/stack (`_select_prompt_modules`): `coder_console.txt`, `coder_web.txt`,
`coder_django.txt`, `coder_repair.txt` (from the 2nd iteration), `coder_tests.txt`. In
agentic mode the base is `coder_agentic.txt`.

**Focused context.** From the 2nd iteration onward the coder does not receive the whole
project: it uses `get_focused_snapshot` to pass only the files involved in errors or
cited by the reviewer's feedback (`_extract_error_file_paths`,
`_extract_reviewer_feedback_file_paths`), saving tokens.

**Immediate checks.** After writing, the coder immediately runs `validate_python_syntax`
(compile check) and `validate_framework_sanity`. For Django projects, the latter
**actually starts** `manage.py migrate` and a real `runserver`, then makes a GET on the
homepage: if it responds ≥500 or does not start, it is an error
(`app/tools/file_tools.py`). The outcomes end up in `lint_results`.

- **Output:** `implementation_summary`, `lint_results`, `artifacts.generated_root`,
  `files_touched`, and increments `coding_iteration`.
- **Routing:** `route_after_coder` → `static_analysis` (if active), then `test_writer`,
  otherwise straight to `reviewer`/`finalizer`.

## 6. `static_analysis` node (deterministic)

- **File:** `app/analysis/static_analyzer.py` (`analyze_generated_project`), invoked as a
  node in `builder.py`.
- Runs static checks on the generated project, cross-referencing them with the
  `benchmark_contract` (e.g. presence of expected selectors/features). Returns
  `static_analysis_results` with `success`, `issues`, `summary`, `fix_hints`.
- Uses no LLM: it is reliable, fast, and costs zero tokens.

## 7. TestWriterAgent (`test_writer`)

- **File:** `app/agents/test_writer.py` · **Prompt:** `test_writer.txt`
- First it runs a **Django sanity check** (`manage.py check`); if it fails, it
  immediately reports `django_manage_check_failed` without writing tests.
- Otherwise it asks the model for a JSON payload of test files, writes them under
  `generated_project/tests/`, validates them at the syntax level, and finally **runs
  `pytest`** on them (`TestTool.run_pytest_targets`). If the model does not produce valid
  JSON, a `fallback_factory` generates generic smoke tests.
- **Output:** `dynamic_test_results`, `test_status` (`passed`/`failed_bug`),
  `artifacts/dynamic_test_summary.md`.
- **Routing:** `route_after_dynamic_tests` → `browser_test_writer` if the project is a
  *website*, otherwise `reviewer`/`finalizer`; if the Django check failed, it goes
  straight to `reviewer`/`finalizer`.

## 8. BrowserTestWriterAgent (`browser_test_writer`)

- **File:** `app/agents/browser_test_writer.py` · **Prompt:** `browser_test_writer.txt`
- Active **only for website projects**. It reuses the parsing logic of
  `TestWriterAgent` but writes **Selenium** tests under
  `generated_project/tests/browser/` and runs them with pytest. The prompt enforces a
  precise *policy* on test servers (pick a free port with
  `socket.bind(('127.0.0.1', 0))`, never hard-code 8000). Fallback: a test that only
  checks Selenium/Chrome availability.
- **Output:** `browser_test_results`, `test_status`.
- **Routing:** `route_after_browser_tests` → `reviewer` or `finalizer`.

## 9. ReviewerAgent (`reviewer`)

- **File:** `app/agents/reviewer.py` · **Prompt:** `reviewer.txt` (+ modules
  `reviewer_console/web/django/tests.txt`)
- **Two operating modes** decided by the state:
  - `analysis_fix_advisor` — if there are lint/static-analysis errors or failed
    validation: the reviewer focuses on the failing files and always returns
    `changes_requested`.
  - `quality_review` — the "normal" qualitative review: approves or requests changes via
    `parse_review_decision`.
- It receives **compacted** versions of the test outcomes (`_compact_test_results`) and a
  *focused snapshot* of the project (excluding `tests/**`). In agentic mode it inspects
  the project on its own with the **read-only** tools (`READ_TOOLS`).
- **Guard:** if the coding iterations are exhausted, it skips the review and leaves the
  state unchanged.
- **Output:** `reviewer_feedback`, `review_status`.
- **Routing:** `route_after_reviewer` → `coder` (if changes are needed and there is
  budget) or `finalizer`.

## 10. `finalizer` node (deterministic)

- **File:** the `finalizer_node` function in `builder.py`.
- Uses no LLM. It aggregates all outcomes (lint, static analysis, dynamic tests,
  browser) and computes a **technical status** (`passed`, `failed_bug`,
  `failed_architecture`, `failed_validation`) and a **`final_status`** (`completed` /
  `incomplete` / `running`). It writes the `artifacts/final_report.json` report with
  requirements, plan, summary, outcomes, iterations, and traces, then marks the
  checkpoint as completed. It ends the graph (`→ END`).

---

## Other files in `app/agents/`

- **`single_agent.py`** — a "monolithic" single-agent variant (prompt
  `single_agent.txt`), an alternative to the multi-agent pipeline for
  comparisons/baselines.
- **`review_decision.py`** — the binary-decision parser shared by the planning reviewer
  and the reviewer.

To understand *how* these agents are orchestrated (who calls whom and when), see
[04_workflow.md](04_workflow.md).
