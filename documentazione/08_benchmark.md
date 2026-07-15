# 08 — Benchmark ProjectEval

**ProjectEval** è il benchmark esterno usato per valutare MASS. Sta in
[`external/ProjectEval/`](../external/ProjectEval/) (framework + dataset). MASS lo
guida tramite l'adattatore in
[`app/benchmark/projecteval_runner.py`](../app/benchmark/projecteval_runner.py).

## Il dataset

Il dataset vive in `external/ProjectEval/data/`:

- `project_eval_project.json` — le definizioni dei progetti (id, tipo, stack, prompt).
- `project_eval_answer.json`, `project_eval_parameter.json` — risposte e parametri di
  riferimento usati dal judge.
- `material/` — file di supporto (CSV, ecc.) per alcuni progetti.

I progetti hanno **tre tipi**: `website`, `console`, `django`. Il tipo determina il
percorso nel grafo (es. solo i *website* passano dal `browser_test_writer`) e i moduli
di prompt selezionati.

> Il caricamento per l'interfaccia avviene in
> `app/ui_backend/projecteval_data.py` (`load_projecteval_projects`). Se il dataset
> manca, la pagina Benchmark mostra un messaggio esplicito invece di un errore.

## Come si esegue

### Da CLI

```bash
python3 -m app.benchmark.projecteval_runner \
  --models-config configs/models_openrouter_qwen36plus.yaml \
  --level 1 \
  --mode direct \
  --project-ids 1,2 \
  --run-judge
```

Argomenti principali (da `parse_args` nel runner):

| Flag | Significato |
|---|---|
| `--models-config` | Config ruolo→modello da usare. |
| `--system-config` | Limiti di iterazione (`configs/system.yaml`). |
| `--level {1,2,3}` | Livello di difficoltà/quantità di aiuto fornito. |
| `--mode {direct,cascade}` | Strategia di esecuzione del benchmark. |
| `--project-ids` | Id separati da virgola oppure `all`. |
| `--core-mode {multi_agent,single_agent,opencode}` | Quale "cuore" genera il progetto: la pipeline multi-agente, il singolo agente, o il tool esterno opencode. |
| `--run-judge` | Esegue il **judge ufficiale** di ProjectEval (scoring reale). |
| `--run-indicators` | Calcola gli indicatori aggiuntivi. |
| `--workspace-root` | Dove salvare i workspace generati. |
| `--reuse-completed-workspaces` / `--resume-interrupted-workspaces` | Riusa/riprende run precedenti. |
| `--parameter-role` / `--parameter-repair-role` | Ruoli per la generazione/riparazione dei parametri ProjectEval. |

Ci sono ruoli extra dedicati al benchmark: `parameter_solver` e `parameter_repairer`
(vedi i `configs/models_*.yaml`), usati per produrre i "parameter values" che il judge
richiede.

### Da UI

Pagina **Benchmark**: scegli config modelli, livello, modalità, id progetti e
(opzionale) override dei modelli per ruolo, poi avvii. Il `BenchmarkRunner`
(`app/ui_backend/benchmark_runner.py`) lancia il runner in sottoprocesso e la UI
mostra l'avanzamento; `ConfigManager` materializza una config di sessione e un
`benchmark_runner_config.yaml` riproducibile.

## Come si legge il punteggio

MASS distingue due metriche (visibili in *Dettaglio sessione* e nel confronto):

- **`local_pass_at_1`** — metrica *proxy* interna: numero di progetti con
  `final_status == "completed"` diviso il totale. È veloce ma ottimistica: dice
  "quanti progetti la pipeline considera conclusi", non quanti passano davvero il
  judge.
- **`fixed_pass_at_1` / `official_score`** — la metrica **ufficiale**: il judge di
  ProjectEval esegue i propri test (selettori/probe) sul progetto generato; il
  punteggio è *test passati sul denominatore fisso di ProjectEval* (il totale dei test
  del benchmark). Si ottiene solo con `--run-judge`. È questa la metrica da riportare.

Il calcolo del pass@1 "fisso" è in `compute_fixed_pass_at_1*` nel runner; l'aggregazione
lato UI è in `SessionManager` (`_extract_fixed_pass_at_1`, `_aggregate_*`).

## Output di una run di benchmark

Per ogni sessione, sotto `sessions/<nome>/` (e nel workspace root), trovi:

- i **workspace per progetto** con il `generated_project/` e gli artefatti del grafo;
- i **risultati** aggregati (`results.json`) e la config della run;
- (con judge) i report per-progetto, lo stdout/stderr del judge e i punteggi;
- eventuale riga aggiunta allo **scoreboard** CSV per confrontare i sistemi.

## Nota storica sui risultati

Negli appunti storici (non inclusi nella consegna) trovi analisi di run passate (es.
il divario tra progetti console e website, o l'impatto dei retry). Sono utili come
contesto, ma i **numeri** si riferiscono a versioni precedenti del codice e dei prompt:
rigenera i benchmark per avere dati attuali.
