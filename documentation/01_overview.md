# 01 — Overview & context

> 🌐 **English** · [🇮🇹 Italiano](../documentazione/01_panoramica.md)

## The problem

Generating software with a single LLM in one pass is fragile: the model tends to
skip requirements, does not verify what it writes, and has no review process. MASS
tackles this by **splitting the work across several specialized agents** and
alternating generative (LLM) stages with **deterministic checks** that do not depend
on the model's judgement.

## The MASS idea

MASS (Multi-Agent Sequential System) is a **sequential pipeline with loops** in which
LLM agents with distinct roles collaborate through a shared state:

```
user request
   → requirement analysis
   → benchmark contract (deterministic)
   → architecture design      ⇄  plan review
   → code writing
   → static analysis (deterministic)
   → test writing & execution (pytest)
   → Selenium browser tests (website projects only)
   → code review              ⇄  fixing (coder)
   → finalization + report
```

Each arrow is an edge of the LangGraph graph; double arrows (⇄) are **loops** bounded
by iteration counters. The details are in
[02_architecture.md](02_architecture.md) and [04_workflow.md](04_workflow.md).

## What makes it different

- **Model-agnostic.** Each role can use a different model, as long as it is reachable
  through an OpenAI-compatible API, Google Gemini, or Mistral. The choice is made in a
  YAML file without touching the code (see [06_configuration.md](06_configuration.md)).
- **Real checks, not just the model's opinion.** Beyond the LLM review, the system
  **actually boots** the generated application (for websites it runs `migrate` + a GET
  on the homepage), runs `pytest`, and, for websites, Selenium tests.
- **Observability.** Every agent call emits events and saves a *transcript* (prompt +
  response) to disk, so a run can be inspected afterwards.
- **Resumption.** A state checkpoint is saved before each node: an interrupted run
  restarts from the right node.

## Two ways to use it

1. **Streamlit Control Center** — a web interface with multi-agent chat, benchmark
   launch and monitoring, and session history and comparison.
2. **CLI** — `app.main` for a single task, `app.benchmark.projecteval_runner` for
   benchmarks. Useful for automation and for understanding the system "in the raw".

## Thesis context

The system originated as a thesis project on multi-agent code generation, evaluated
primarily on the **ProjectEval** benchmark (*website*, *console*, and *Django*
projects). This repository contains the thesis code with extended documentation meant
to support continuity of the work.

## Minimal glossary

| Term | Meaning |
|---|---|
| **Agent** | A role in the workflow; in most cases it wraps an LLM call with a dedicated prompt. |
| **Role** | The key that maps an agent to a model in the `configs/models_*.yaml` files (e.g. `coder`, `reviewer`). |
| **GraphState** | The shared typed dictionary that flows between graph nodes. |
| **Node** | A LangGraph graph function; it can be an LLM agent or a deterministic step. |
| **Routing** | The functions that decide the next node based on the state. |
| **Provider** | The concrete LLM client implementation (`openai_compatible`, `gemini_native`, `mistral`, `mock`). |
| **ProjectEval** | The external benchmark used to evaluate runs. |
| **Pass@1** | First-generation success metric, computed on the benchmark tests. |
| **Mixture-of-models** | Assigning different models to different roles within the same run. |
