# Handbook MASS — Documentazione

> 🌐 [🇬🇧 English](../documentation/README.md) · **Italiano**

Questa è la documentazione principale e aggiornata del sistema **MASS**
(Multi-Agent Sequential System). È scritta per chi eredita il progetto e deve
capirlo, eseguirlo ed estenderlo senza avere accesso al contesto originale.

## Come leggere l'handbook

Se parti da zero, l'ordine consigliato è:

1. **[Panoramica e contesto](01_panoramica.md)** — cos'è MASS e a che problema risponde.
2. **[Architettura](02_architettura.md)** — la visione d'insieme: multi-agente + LangGraph.
3. **[Gli agenti](03_agenti.md)** — cosa fa ogni agente nel dettaglio.
4. **[Workflow e orchestrazione](04_workflow.md)** — come il grafo lega tutto insieme.
5. **[Layer LLM e provider](05_llm_provider.md)** — come i modelli vengono astratti e collegati.
6. **[Configurazione](06_configurazione.md)** — i file `configs/*.yaml`.
7. **[Installazione e uso](07_uso.md)** — far girare il sistema (UI e CLI).
8. **[Benchmark ProjectEval](08_benchmark.md)** — valutazione automatica.
9. **[Come estendere il sistema](09_estendere.md)** — ricette pratiche per modificarlo.
10. **[Deploy su HPC con vLLM](10_deploy_vllm.md)** — servire un modello locale.
11. **[Mappa del repository](11_mappa_repository.md)** — riferimento file per file.

## In una frase

> MASS riceve un task in linguaggio naturale, lo fa passare attraverso un team di
> agenti LLM (analista requisiti, architetto, revisore del piano, coder, test writer,
> revisore) orchestrati da una macchina a stati LangGraph, intervalla le fasi LLM con
> **verifiche deterministiche** (analisi statica, avvio reale dell'app, pytest,
> Selenium) e produce un progetto software con un report finale sul suo stato.
