# 07 — Installation & usage

> 🌐 **English** · [🇮🇹 Italiano](../documentazione/07_uso.md)

## Requirements

- **Python 3.9+** (tested up to 3.14).
- An API key for at least one provider (typically **OpenRouter**) to use real models.
  Without keys you can still navigate the UI and use the `mock` clients.

## Installation

### Zero-config launch (recommended)

The scripts create the virtualenv and install the dependencies on first run.

- **macOS:** double-click `start_ui.command`, or from the terminal `./start_ui.command`.
  If macOS blocks execution: `chmod +x start_ui.command`.
- **Windows:** double-click `start_ui.bat`.

On first run `.venv` is created, `requirements.txt` is installed, and the browser opens
at <http://localhost:8501>.

### Manual setup

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## API keys

Create a `.env` file at the root (see [06_configuration.md](06_configuration.md)):

```env
OPENROUTER_API_KEY=...
HF_TOKEN=...
```

or enter them from the **🔑 Your API keys** side section in the UI.

---

## Mode 1 — Control Center (web interface)

Launch: `streamlit run streamlit_app.py` (or via launcher). The pages (`pages/`):

- **Dashboard** (`streamlit_app.py`) — overall metrics and recent sessions.
- **Chat** (`pages/1_Chat.py`) — multi-agent chat. You create/choose a session from the
  sidebar, select the models config, and write a request; you see the agent **timeline**
  in real time with prompts and responses.
- **Benchmark** (`pages/2_Benchmark.py`) — configure and run a ProjectEval run (level,
  mode, project ids, per-role models) and monitor its progress.
- **Sessions** (`pages/3_Sessioni.py`) — list and quick actions on sessions.
- **Session detail** (`pages/4_Dettaglio_Sessione.py`) — per-project results, scores,
  artifacts.
- **Session comparison** (`pages/5_Confronto_Sessioni.py`) — comparison across runs.

The UI backend is in [`app/ui_backend/`](../app/ui_backend/): `SessionManager` (session
persistence), `AgentRunner` (runs a chat run in a thread and streams events),
`BenchmarkRunner`, `ConfigManager`, `theme`, `user_keys`.

> **Operational note.** The Streamlit config (`.streamlit/config.toml`) has
> `fileWatcherType = "none"`: code changes do **not** reload on their own, the server
> must be restarted.

### Chat: typical steps

1. Sidebar → **New session**, give it a name, **Create / Use session**.
2. Select a **Models config** (e.g. `configs/models_openrouter_qwen36plus.yaml`).
3. Write the request and send. The timeline shows requirement analyzer → architect →
   coder → test → reviewer, with prompts and responses available for inspection.

---

## Mode 2 — Command line (CLI)

Activate the virtualenv (`source .venv/bin/activate`).

### Single task

```bash
python3 -m app.main \
  --models-config configs/models_openrouter_qwen36plus.yaml \
  --task "Create a Python CLI password manager with pytest tests" \
  --workspace ./workspace
```

Flags (`app/main.py`): `--task`, `--workspace`, `--models-config`, `--system-config`.
At the end of the run it prints `final_status`, the summary, the test results, and the
report path. The generated project is in `workspace/generated_project/`.

### ProjectEval benchmark

```bash
python3 -m app.benchmark.projecteval_runner \
  --models-config configs/models_openrouter_qwen36plus.yaml \
  --level 1 --mode direct --project-ids 1,2
```

Details and scoring in [08_benchmark.md](08_benchmark.md).
