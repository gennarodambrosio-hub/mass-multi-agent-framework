<p align="center">
  <img src="MASS_logo.png" alt="MASS logo" width="160">
</p>

<h1 align="center">MASS — Multi-Agent Sequential System</h1>

<p align="center">
  <em>A model-agnostic, multi-agent framework for autonomous software development.</em>
</p>

---

MASS turns a natural-language request into a **verified software project**. A team
of specialized LLM agents — *requirement analysis → architecture → coding → test →
review* — collaborates inside a [LangGraph](https://github.com/langchain-ai/langgraph)
state machine, with **deterministic verification** (static analysis, real app boot,
pytest, Selenium browser tests) interleaved between the LLM stages so the system
never relies on the model's judgement alone.

The framework is **model-agnostic** and supports **mixture-of-models**: any model
reachable through an OpenAI-compatible API (OpenRouter, local/HPC vLLM endpoints, …),
Google Gemini or Mistral can be assigned to each role via a YAML file — even mixing
different models per role.

> 🎓 Developed as my MSc thesis in Computer Engineering at the **University of Salerno**
> (*"A Mixture-of-Models Multi-Agent Framework for Autonomous Software Development"*,
> 110/110 cum laude, July 2026) — [read the full thesis (PDF)](thesis/Master_Thesis_Gennaro_DAmbrosio.pdf).

## ✨ Highlights

- **Team of 6+ specialized agents** orchestrated in a LangGraph graph, with iterative
  *plan-review* (architect ⇄ planning reviewer) and *code-fix* (reviewer ⇄ coder) loops.
- **Deterministic verification** beyond the LLM — static analysis, startup smoke test,
  pytest, and Selenium — gate the generated code.
- **Mixture-of-models** — assign a different model to each role through `configs/*.yaml`.
- **Streamlit Control Center** — interactive multi-agent chat, benchmark execution and
  monitoring, persistent session history, and run comparison.
- **ProjectEval benchmark** integration with automatic **Pass@1** scoring.
- **Checkpoint & resume** — every graph node snapshots its state, so an interrupted run
  can continue from where it stopped.

## 🏗️ Architecture

```
  natural-language task
          │
          ▼
   Requirement Analyzer ─► Architect ⇄ Planning Reviewer      (plan-review loop)
                                       │
                                       ▼
                             Coder ⇄ Reviewer                 (code-fix loop)
                                       │
          ┌────────────────────────────┼───────────────────────────┐
          ▼                            ▼                            ▼
   static analysis            pytest / Selenium              real app boot   (deterministic gates)
          └────────────────────────────┼───────────────────────────┘
                                       ▼
                            verified software project
```

Full explanation in [`documentazione/02_architettura.md`](documentazione/02_architettura.md).

## 🚀 Quickstart

Zero-config launcher (creates the virtualenv and installs dependencies on first run):

```bash
# macOS
./start_ui.command
# Windows
start_ui.bat
```

Manual setup (Python 3.9+):

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run streamlit_app.py     # opens the Control Center at http://localhost:8501
```

Without API keys the system stays fully navigable using deterministic **mock** clients.

## 🔑 API keys

Keys live in a git-ignored `.env` at the project root (or can be set from the web UI):

```env
OPENROUTER_API_KEY=your_openrouter_key
HF_TOKEN=your_huggingface_token
```

## 🕹️ Usage

**CLI — single task:**

```bash
python3 -m app.main \
  --models-config configs/models_openrouter_qwen36plus.yaml \
  --task "Create a Python CLI password manager with pytest tests" \
  --workspace ./workspace
```

**CLI — ProjectEval benchmark:**

```bash
python3 -m app.benchmark.projecteval_runner \
  --models-config configs/models_openrouter_qwen36plus.yaml \
  --level 1 --mode direct --project-ids 1,2
```

> ℹ️ The benchmark needs the third-party **ProjectEval** dataset placed under
> `external/ProjectEval/` (not bundled here — see
> [`documentazione/08_benchmark.md`](documentazione/08_benchmark.md)).

## 🗂️ Repository map

```text
streamlit_app.py     Control Center entrypoint (Streamlit dashboard)
pages/               Streamlit pages (Chat, Benchmark, Sessions, …)
app/
  main.py            CLI entrypoint for a single task
  workflow.py        LangGraph state-machine bootstrap
  graph/             graph builder, shared state, routing, checkpointing
  agents/            one LLM agent per role + BaseAgent
  prompts/           per-agent system prompts (.txt)
  llm/               LLM abstraction layer + provider clients
  tools/             FileTool, TestTool, agentic tools
  analysis/          deterministic static analysis
  benchmark/         ProjectEval runner + contract
  ui_backend/        UI backend: sessions, runner, theme, keys
configs/             per-role model YAMLs (models_*.yaml) + system.yaml
documentazione/      detailed documentation (handbook)
tests/               framework unit tests
```

## 🛠️ Tech stack

Python · LangGraph · Streamlit · OpenAI-compatible / Gemini / Mistral providers ·
pytest · Selenium

## 📚 Documentation

Detailed docs cover architecture, agents, workflow, LLM providers, configuration,
usage, benchmark, extension guide, and HPC/vLLM deployment, in both languages:

- 🇬🇧 **English** — [`documentation/`](documentation/README.md)
- 🇮🇹 **Italiano** — [`documentazione/`](documentazione/README.md)

## 📄 License

Released under the [MIT License](LICENSE).
