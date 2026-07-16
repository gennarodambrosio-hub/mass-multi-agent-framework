# 08 — ProjectEval benchmark

> 🌐 **English** · [🇮🇹 Italiano](../documentazione/08_benchmark.md)

**ProjectEval** is the external benchmark used to evaluate MASS. MASS drives it through
the adapter in
[`app/benchmark/projecteval_runner.py`](../app/benchmark/projecteval_runner.py).

> ℹ️ ProjectEval is a **third-party** benchmark and is **not bundled** in this
> repository. To run the benchmark, place its framework + dataset under
> `external/ProjectEval/`. The code and the Benchmark page expect exactly that path.

## The dataset

The dataset lives in `external/ProjectEval/data/`:

- `project_eval_project.json` — the project definitions (id, type, stack, prompt).
- `project_eval_answer.json`, `project_eval_parameter.json` — reference answers and
  parameters used by the judge.
- `material/` — supporting files (CSV, etc.) for some projects.

The projects come in **three types**: `website`, `console`, `django`. The type determines
the path through the graph (e.g. only *websites* go through the `browser_test_writer`)
and the selected prompt modules.

> Loading for the interface happens in `app/ui_backend/projecteval_data.py`
> (`load_projecteval_projects`). If the dataset is missing, the Benchmark page shows an
> explicit message instead of an error.

## How to run it

### From the CLI

```bash
python3 -m app.benchmark.projecteval_runner \
  --models-config configs/models_openrouter_qwen36plus.yaml \
  --level 1 \
  --mode direct \
  --project-ids 1,2 \
  --run-judge
```

Main arguments (from `parse_args` in the runner):

| Flag | Meaning |
|---|---|
| `--models-config` | Role→model config to use. |
| `--system-config` | Iteration limits (`configs/system.yaml`). |
| `--level {1,2,3}` | Difficulty level / amount of help provided. |
| `--mode {direct,cascade}` | Benchmark execution strategy. |
| `--project-ids` | Comma-separated ids or `all`. |
| `--core-mode {multi_agent,single_agent,opencode}` | Which "core" generates the project: the multi-agent pipeline, the single agent, or the external opencode tool. |
| `--run-judge` | Runs the **official ProjectEval judge** (real scoring). |
| `--run-indicators` | Computes the additional indicators. |
| `--workspace-root` | Where to save the generated workspaces. |
| `--reuse-completed-workspaces` / `--resume-interrupted-workspaces` | Reuse/resume previous runs. |
| `--parameter-role` / `--parameter-repair-role` | Roles for ProjectEval parameter generation/repair. |

There are extra benchmark-dedicated roles: `parameter_solver` and `parameter_repairer`
(see the `configs/models_*.yaml`), used to produce the "parameter values" that the judge
requires.

### From the UI

**Benchmark** page: choose the models config, level, mode, project ids, and (optionally)
per-role model overrides, then launch. The `BenchmarkRunner`
(`app/ui_backend/benchmark_runner.py`) launches the runner in a subprocess and the UI
shows the progress; `ConfigManager` materializes a session config and a reproducible
`benchmark_runner_config.yaml`.

## How to read the score

MASS distinguishes two metrics (visible in *Session detail* and in the comparison):

- **`local_pass_at_1`** — an internal *proxy* metric: the number of projects with
  `final_status == "completed"` divided by the total. It is fast but optimistic: it says
  "how many projects the pipeline considers finished", not how many actually pass the
  judge.
- **`fixed_pass_at_1` / `official_score`** — the **official** metric: the ProjectEval judge
  runs its own tests (selectors/probes) on the generated project; the score is *tests
  passed over ProjectEval's fixed denominator* (the total of the benchmark tests). It is
  obtained only with `--run-judge`. This is the metric to report.

The "fixed" pass@1 computation is in `compute_fixed_pass_at_1*` in the runner; the
UI-side aggregation is in `SessionManager` (`_extract_fixed_pass_at_1`, `_aggregate_*`).

## Output of a benchmark run

For each session, under `sessions/<name>/` (and in the workspace root), you find:

- the **per-project workspaces** with the `generated_project/` and the graph artifacts;
- the aggregated **results** (`results.json`) and the run config;
- (with judge) the per-project reports, the judge's stdout/stderr, and the scores;
- an optional row added to the CSV **scoreboard** to compare systems.

## Historical note on results

Historical notes (not included in the delivery) contain analyses of past runs (e.g. the
gap between console and website projects, or the impact of retries). They are useful as
context, but the **numbers** refer to previous versions of the code and prompts:
regenerate the benchmarks for current data.
