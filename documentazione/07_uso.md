# 07 — Installazione e uso

## Requisiti

- **Python 3.9+** (testato fino a 3.14).
- Una chiave API di almeno un provider (tipicamente **OpenRouter**) per usare modelli
  reali. Senza chiavi puoi comunque navigare la UI e usare i client `mock`.

## Installazione

### Avvio zero-config (consigliato)

Gli script creano il virtualenv e installano le dipendenze al primo avvio.

- **macOS:** doppio clic su `Start UI.app` oppure `start_ui.command`, o da terminale
  `./start_ui.command`. Se macOS blocca l'esecuzione: `chmod +x start_ui.command`.
- **Windows:** doppio clic su `start_ui.bat`.

Al primo avvio viene creata `.venv`, installato `requirements.txt` e aperto il browser
su <http://localhost:8501>.

### Setup manuale

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Chiavi API

Crea un file `.env` nella root (vedi [06_configurazione.md](06_configurazione.md)):

```env
OPENROUTER_API_KEY=...
HF_TOKEN=...
```

oppure inseriscile dalla sezione laterale **🔑 Le tue chiavi API** nella UI.

---

## Modalità 1 — Control Center (interfaccia web)

Avvio: `streamlit run streamlit_app.py` (o via launcher). Le pagine (`pages/`):

- **Dashboard** (`streamlit_app.py`) — metriche complessive e sessioni recenti.
- **Chat** (`pages/1_Chat.py`) — chat multi-agente. Crei/scegli una sessione dalla
  barra laterale, selezioni la config modelli e scrivi una richiesta; vedi in tempo
  reale la **timeline** degli agenti con prompt e risposte.
- **Benchmark** (`pages/2_Benchmark.py`) — configuri ed esegui una run ProjectEval
  (livello, modalità, id progetti, modelli per ruolo) e ne monitori l'avanzamento.
- **Sessioni** (`pages/3_Sessioni.py`) — elenco e azioni rapide sulle sessioni.
- **Dettaglio sessione** (`pages/4_Dettaglio_Sessione.py`) — risultati per progetto,
  punteggi, artefatti.
- **Confronto sessioni** (`pages/5_Confronto_Sessioni.py`) — confronto tra più run.

Il backend della UI è in [`app/ui_backend/`](../app/ui_backend/): `SessionManager`
(persistenza delle sessioni), `AgentRunner` (esegue una chat run in un thread e
trasmette gli eventi), `BenchmarkRunner`, `ConfigManager`, `theme`, `user_keys`.

> **Nota operativa.** La config Streamlit (`.streamlit/config.toml`) ha
> `fileWatcherType = "none"`: le modifiche al codice **non** ricaricano da sole, va
> riavviato il server.

### Chat: passi tipici

1. Barra laterale → **Nuova sessione**, dai un nome, **Crea / Usa sessione**.
2. Seleziona una **Config modelli** (es. `configs/models_openrouter_qwen36plus.yaml`).
3. Scrivi la richiesta e invia. La timeline mostra requirement analyzer → architect →
   coder → test → reviewer, con prompt e risposte consultabili.

---

## Modalità 2 — Riga di comando (CLI)

Attiva il virtualenv (`source .venv/bin/activate`).

### Task singolo

```bash
python3 -m app.main \
  --models-config configs/models_openrouter_qwen36plus.yaml \
  --task "Crea una CLI Python per un password manager con test pytest" \
  --workspace ./workspace
```

Flag (`app/main.py`): `--task`, `--workspace`, `--models-config`, `--system-config`.
A fine run stampa `final_status`, il riepilogo, i risultati dei test e il percorso del
report. Il progetto generato è in `workspace/generated_project/`.

### Benchmark ProjectEval

```bash
python3 -m app.benchmark.projecteval_runner \
  --models-config configs/models_openrouter_qwen36plus.yaml \
  --level 1 --mode direct --project-ids 1,2
```

Dettagli e scoring in [08_benchmark.md](08_benchmark.md).
