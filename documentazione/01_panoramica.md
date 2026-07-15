# 01 — Panoramica e contesto

## Il problema

Generare software con un singolo LLM in un'unica passata è fragile: il modello
tende a saltare requisiti, non verifica ciò che scrive e non ha un processo di
revisione. MASS affronta il problema **scomponendo il lavoro tra più agenti
specializzati** e alternando le fasi generative (LLM) a **verifiche deterministiche**
che non dipendono dal giudizio del modello.

## L'idea di MASS

MASS (Multi-Agent Sequential System) è una pipeline **sequenziale con loop** in cui
agenti LLM con ruoli distinti collaborano attraverso uno stato condiviso:

```
richiesta utente
   → analisi dei requisiti
   → contratto di benchmark (deterministico)
   → progettazione dell'architettura  ⇄  revisione del piano
   → scrittura del codice
   → analisi statica (deterministica)
   → scrittura ed esecuzione test (pytest)
   → test browser Selenium (solo progetti website)
   → revisione del codice  ⇄  correzione (coder)
   → finalizzazione + report
```

Ogni freccia è un arco del grafo LangGraph; le frecce doppie (⇄) sono **loop**
limitati da contatori di iterazione. Il dettaglio è in
[02_architettura.md](02_architettura.md) e [04_workflow.md](04_workflow.md).

## Cosa lo rende diverso

- **Model-agnostic.** Ogni ruolo può usare un modello diverso, purché raggiungibile
  via API OpenAI-compatible, Google Gemini o Mistral. La scelta si fa in un file YAML
  senza toccare il codice (vedi [06_configurazione.md](06_configurazione.md)).
- **Verifiche reali, non solo opinioni del modello.** Oltre alla review LLM, il
  sistema **avvia davvero** l'applicazione generata (per i website fa `migrate` +
  una GET sulla homepage), esegue `pytest` e, per i siti, test Selenium.
- **Osservabilità.** Ogni chiamata a un agente emette eventi e salva un *transcript*
  (prompt + risposta) su disco, così una run è ispezionabile a posteriori.
- **Ripartenza.** Prima di ogni nodo viene salvato un checkpoint dello stato: una run
  interrotta riparte dal nodo giusto.

## Due modi di usarlo

1. **Control Center Streamlit** — interfaccia web con chat multi-agente, avvio e
   monitoraggio dei benchmark, storico e confronto delle sessioni.
2. **CLI** — `app.main` per un singolo task, `app.benchmark.projecteval_runner` per i
   benchmark. Utile per automazione e per capire il sistema "a nudo".

## Contesto di tesi

Il sistema nasce come progetto di tesi sulla generazione di codice multi-agente,
valutato principalmente sul benchmark **ProjectEval** (progetti *website*, *console*
e *Django*). Il repository pubblico gemello è
<https://github.com/genn888/MASS_delivery>; questo repository (privato) contiene lo
stesso codice con documentazione estesa pensata per la continuità del lavoro.

## Glossario minimo

| Termine | Significato |
|---|---|
| **Agente** | Un ruolo del workflow; nella maggior parte dei casi avvolge una chiamata LLM con un prompt dedicato. |
| **Ruolo (role)** | La chiave con cui un agente è mappato a un modello nei file `configs/models_*.yaml` (es. `coder`, `reviewer`). |
| **GraphState** | Il dizionario tipizzato condiviso che scorre tra i nodi del grafo. |
| **Nodo** | Una funzione del grafo LangGraph; può essere un agente LLM o un passo deterministico. |
| **Routing** | Le funzioni che decidono il nodo successivo in base allo stato. |
| **Provider** | L'implementazione concreta del client LLM (`openai_compatible`, `gemini_native`, `mistral`, `mock`). |
| **ProjectEval** | Il benchmark esterno usato per valutare le run. |
| **Pass@1** | Metrica di successo alla prima generazione, calcolata sui test del benchmark. |
| **Mixture-of-models** | Assegnare modelli diversi a ruoli diversi nello stesso run. |
