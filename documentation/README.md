# MASS Handbook — Documentation

> 🌐 **English** · [🇮🇹 Italiano](../documentazione/README.md)

This is the main, up-to-date documentation for **MASS** (Multi-Agent Sequential
System). It is written so that someone taking over the project can understand,
run, and extend it without access to the original context.

## How to read the handbook

If you are starting from scratch, the recommended order is:

1. **[Overview & context](01_overview.md)** — what MASS is and the problem it solves.
2. **[Architecture](02_architecture.md)** — the big picture: multi-agent + LangGraph.
3. **[The agents](03_agents.md)** — what each agent does in detail.
4. **[Workflow & orchestration](04_workflow.md)** — how the graph ties everything together.
5. **[LLM layer & providers](05_llm_provider.md)** — how models are abstracted and plugged in.
6. **[Configuration](06_configuration.md)** — the `configs/*.yaml` files.
7. **[Installation & usage](07_usage.md)** — running the system (UI and CLI).
8. **[ProjectEval benchmark](08_benchmark.md)** — automatic evaluation.
9. **[Extending the system](09_extending.md)** — practical recipes for modifying it.
10. **[HPC deployment with vLLM](10_deploy_vllm.md)** — serving a local model.
11. **[Repository map](11_repository_map.md)** — file-by-file reference.

Appendices (HPC/vLLM setup logs): [vLLM setup appendix](appendix_vllm_setup.md) ·
[MiniMax-M2.7](minimax_m27_hpc_vllm_setup.md) ·
[Qwen2.5-Coder-32B](qwen25_coder_32b_hpc_vllm_setup.md) ·
[Qwen3.6](qwen36_hpc_setup.md).

## In one sentence

> MASS takes a natural-language task, runs it through a team of LLM agents
> (requirement analyst, architect, planning reviewer, coder, test writer, reviewer)
> orchestrated by a LangGraph state machine, interleaves the LLM stages with
> **deterministic checks** (static analysis, real app boot, pytest, Selenium), and
> produces a software project together with a final report on its status.
