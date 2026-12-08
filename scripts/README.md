# scripts/

Every script, grouped by what it is for. Each one's header comment says how to run it.
Run them from the repository root (`python scripts/<name>.py ...`); the `.sh` files that
run on cluster nodes are started by the job files in `cluster/templates/`, not by hand.

## Shared helpers

| Script | What it does |
|---|---|
| `apptainer_util.py` | Apptainer plumbing: where large files live, how images are built, and the only way anything gets deleted |
| `layout.py` | where the pipeline reads and writes: the repository, or a run folder |
| `instances.py` | reading an instance's metadata on the build side |
| `build_config.py` | per-project build settings for the Docker images |
| `serve_triage_model.sh` | serve an open-weight model on a Scholar GB10 node (profiles in `triage/models.json`) |

## 1. Finding candidate pull requests

| Script | What it does |
|---|---|
| `filter_candidates.py` | fetch PRs and apply the hard filters (Zephyr, Mynewt) |
| `zephyr_env.py` | twister facts about a Zephyr PR, from its own commits |
| `dry_run.py` | twister dry run: which of a Zephyr PR's scenarios can run on our boards |
| `riot_env.py` | facts about RIOT at one commit: a PR's commits, its native board, its build image |
| `riot_select.py` | which tests a RIOT PR changes, and whether they can run here |
| `riot_check.py` | the quick check for RIOT: does the fix turn its tests from failing to passing? |
| `nuttx_candidates.py` | fetch and cache the NuttX PR records that triage reads |
| `mynewt_candidates.py` | discover and enrich Mynewt unit-test PR candidates |
| `contiki_ng_candidates.py` | Contiki-NG PR discovery and its inventory of runnable tests |

## 2. Triage with a model

Decide whether a PR makes a fair problem, pick its tests and write the problem statement.

| Script | What it does |
|---|---|
| `triage_prs.py` | Zephyr triage with a served open-weight model, scored against a gold set |
| `riot_triage.py` | RIOT triage: reject poor tasks, tag fix or feature, write the statement |
| `riot_llm_node.sh` | one node of RIOT's triage job (`cluster/templates/riot_llm.sbatch`) |
| `riot_apply_triage.py` | the last RIOT steps: put the verdicts into the instances, publish the accepted ones |
| `triage_nuttx_prs.py` | NuttX triage, scored against its gold set |
| `nuttx_config.py`, `nuttx_config_probe.py` | the effective configuration of a proposed NuttX pair (the probe runs inside the image) |
| `nuttx_platforms.py` | where a NuttX instance runs: the simulator or a QEMU board |
| `triage_mynewt_prs.py` | Mynewt triage, scored on a partial gold set |
| `nuttx_ga.py`, `ga_pool.sh`, `ga_worker.py` | NuttX prompt tuning: a genetic search over triage prompt and sampling variants |

## 3. Building and validating problems

| Script | What it does |
|---|---|
| `twister_pipeline.py` | Zephyr end to end after triage: generate, build, validate, promote, clean up |
| `generate_instance.py` | a Zephyr or Mynewt instance from a triage verdict |
| `generate_nuttx_instance.py`, `render_nuttx_instance.py` | a NuttX instance from a verdict; its Apptainer recipe |
| `render_mynewt_instance.py` | a Mynewt instance's Apptainer recipe |
| `riot_instance.py` | a RIOT instance as a small layer on its era's shared image, and its validation |
| `contiki_ng_pipeline.py`, `contiki_ng_inputs.py` | Contiki-NG packaging and validation; its test inputs |
| `build_bases.py` | build the shared base images |
| `build_instances.py` | build an instance's image |
| `validate_instance.py` | the instance's tests must fail before the fix and pass with it |
| `nuttx_leakcheck.py`, `mynewt_leakcheck.py`, `contiki_ng_leakcheck.py` | check that an image holds nothing of the fix or of later history |
| `mynewt_network.py` | network isolation for Mynewt containers |
| `promote_instance.py` | move a validated instance into `apptainer/instances/` |
| `cleanup_instance.py` | free the space a validated Zephyr instance used |
| `registry.py` | publish validated images to the container registry, and pull them |
| `zephyr_gitlayer.py` | a Zephyr instance's one-commit git layer, which hides the project's later history |

## 4. Problem statements

| Script | What it does |
|---|---|
| `verify_statements.py` | check and repair the problem statements (is each one specified well enough?) |
| `verify_statements_node.sh` | one node of that job (`cluster/templates/verify_statements.sbatch`) |
| `verify_prompts/` | the prompts the checking model gets |
| `nuttx_statement.py` | write or recheck a NuttX instance's statement with the served model |

## 5. Evaluating models on the cluster

Started by the job files in `cluster/templates/` (see `docs/running_on_scholar.md`, section 13).

| Script | Job file | What it does |
|---|---|---|
| `eval_zephyr_node.sh` | `eval_zephyr.sbatch` | one node: serve the model and run Zephyr agents against it |
| `eval_zephyr_group.sh` | `eval_zephyr_multi.sbatch`, `eval_zephyr_het.sbatch`, `eval_riot_multi.sbatch` | one node of a model served across several nodes |
| `eval_riot_remote.sh` | `eval_riot_multi.sbatch` | RIOT agents on a cpu node, against servers on GB10 nodes |
| `eval_riot_server.sh`, `eval_riot_agents.sh` | `eval_riot.sbatch` | the single-node RIOT job; the Mynewt, Contiki-NG and NuttX x86 jobs are copies of it (`cluster/test_eval_runners.py` keeps them in step) |
| `eval_nuttx_node.sh` | `eval_nuttx.sbatch` | NuttX, aarch64 problems |
| `eval_nuttx_x86_server.sh`, `eval_nuttx_x86_agents.sh` | `eval_nuttx_x86.sbatch` | NuttX, x86_64 problems |
| `eval_mynewt_server.sh`, `eval_mynewt_agents.sh` | `eval_mynewt.sbatch` | Mynewt |
| `eval_contiki_ng_server.sh`, `eval_contiki_ng_agents.sh` | `eval_contiki_ng.sbatch` | Contiki-NG |
| `eval_pilot_server.sh`, `eval_pilot_riot.sh` | `eval_pilot.sbatch` | the model pilots: several models side by side in one job |

## 6. Results

| Script | What it does |
|---|---|
| `sample_problems.py` | draw a project's evaluation sample (stratified, the same for every model) |
| `reference_fixes.py` | the size of each evaluated problem's reference fix (`eval-sets/reference_fixes.csv`) |
| `compile_results.py` | every table and chart of `results/report.md` from the committed run records |
| `plot_pass_rates.py` | the chart of pass rates against SWE-bench Verified |

## Tests

`tests/` holds the unit tests: `python -m unittest discover -s scripts/tests`.
