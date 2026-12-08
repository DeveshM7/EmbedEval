# cluster/

Running EmbedEval on Purdue's Scholar cluster: making problems from pull requests (the
pipeline) and evaluating models on them. How to use it: `docs/running_on_scholar.md`; how
it works: `docs/pipeline_internals.md`. Each file's header comment says how to run it.

```
cluster/
├── *.py          the pipeline: settings, setup, preparing, submitting and reporting runs
├── templates/    job templates the pipeline fills in and submits itself
├── jobs/         job files you submit yourself with sbatch (evaluations, RIOT, statements)
└── test_*.py     tests
```

## Setup and settings

| File | What it does |
|---|---|
| `config.example.yaml` | the settings, with defaults; copy to `config.yaml` (not in git) to change them |
| `config.py` | reads the settings: `config.example.yaml` overlaid by your `config.yaml` |
| `setup.py` | one-time setup on Scholar, and a check that everything is in place |
| `setup_riot.py` | the same for RIOT (writes and submits `templates/riot_setup.sbatch`) |

## The pipeline: from pull requests to validated problems

A run goes: `prepare.py` (on the node you are on), then `submit.py` (one Slurm job), then
`report.py`; valid problems are then promoted with `scripts/promote_instance.py`.

| File | What it does |
|---|---|
| `prepare.py` | prepare a run: everything before the cluster job |
| `submit.py` | submit a prepared run to Slurm (fills in `templates/pipeline.sbatch` or `templates/phase.sbatch`) |
| `node_worker.py` | one node's part of a run's work, started on every node of the job |
| `claims.py` | the work queue of a phase: which node has which PR |
| `status.py` | each PR's progress in a run (`<run>/status/<pr>.json`) |
| `ledger.py` | every PR's settled outcome across runs, so no PR is processed twice |
| `report.py` | a run's results: the funnel from PRs to valid problems, and each PR's outcome |
| `census.py` | where every candidate of a campaign ended, across its runs |

### `templates/`: filled in by the pipeline

| File | Filled in by | What it is |
|---|---|---|
| `pipeline.sbatch` | `submit.py` | the job of a whole run (Zephyr) |
| `phase.sbatch` | `submit.py` | the job of one phase (`triage`, `observe`, `statement`, `validate`; Mynewt, NuttX, Contiki-NG) |
| `riot_setup.sbatch` | `setup_riot.py` | RIOT's one-time setup on an x86 node |

## `jobs/`: submitted with sbatch

### Evaluating a model

Each job runs one model on one project's problems: model servers on the GB10 nodes, agents
on the same nodes or on x86 `cpu` nodes, and grading (the rules and results: `docs/evaluation.md`;
the models: `docs/models.md`). Settings and an example command are in
each file's header; the node scripts they start are in `scripts/` (see `scripts/README.md`).

| File | Project | Shape |
|---|---|---|
| `eval_zephyr.sbatch` | Zephyr | one server per node, agents on the same node |
| `eval_zephyr_multi.sbatch` | Zephyr | one server across several nodes (larger models), agents on its nodes |
| `eval_zephyr_het.sbatch` | Zephyr | `eval_zephyr_multi` over both GB10 partitions at once (`spark-batch` and `spark-interactive`) |
| `eval_riot.sbatch` | RIOT | one-node servers, agents on `cpu` nodes; the Mynewt, Contiki-NG and NuttX x86 jobs are copies of it (`test_eval_runners.py` keeps them in step) |
| `eval_riot_multi.sbatch` | RIOT | servers across several nodes, agents on `cpu` nodes (the full RIOT evaluation) |
| `eval_nuttx.sbatch` | NuttX | the 18 aarch64 problems, as `eval_zephyr` |
| `eval_nuttx_x86.sbatch` | NuttX | the 11 x86_64 problems, as `eval_riot` |
| `eval_mynewt.sbatch` | Mynewt | as `eval_riot` |
| `eval_contiki_ng.sbatch` | Contiki-NG | as `eval_riot` |

### Making the RIOT problems

RIOT has its own steps, outside `submit.py`: `setup_riot.py` once, then

| File | What it does |
|---|---|
| `riot_x86.sbatch` | the x86 stages on `cpu` nodes: `select` (which tests a PR changes), `check` (does the fix turn them from failing to passing), `instance` (build and validate) |
| `riot_llm.sbatch` | the triage stage on GB10 nodes: the model judges each valid problem and writes its statement (`scripts/riot_llm_node.sh`, `scripts/riot_triage.py`) |

then `scripts/riot_apply_triage.py` puts the verdicts into the problems and publishes them.

### Checking problem statements

| File | What it does |
|---|---|
| `verify_statements.sbatch` | the review step of `scripts/verify_statements.py`: each node serves the model and reviews its share of the statements |

## Tests

| File | What it checks |
|---|---|
| `test_eval_runners.py` | the evaluation jobs and node scripts: the work queue, results, images, and that every runner keeps the main runners' settings |
| `test_nuttx_cluster.py` | NuttX phase jobs: preparing, submitting against a fake scheduler, per-architecture work |
| `test_mynewt_cluster.py` | Mynewt runs of the pipeline |
| `test_contiki_cluster.py` | Contiki-NG runs: project isolation and the split phases |

Run one with `python -m unittest cluster.test_eval_runners` from the repository root.
