# EmbedEval: the detailed guide

How to set up, build, validate and run EmbedEval, project by project. The
[README](../README.md) gives the overview; this guide holds the details.

## Contents

- [Requirements](#requirements)
- [Two halves of the project](#two-halves-of-the-project)
- [Quick start](#quick-start)
- [Selecting instances](#selecting-instances) and [models](#selecting-models)
- [Where results go](#where-results-go)
- [How an instance works](#how-an-instance-works)
- [Validating an instance](#validating-an-instance)
- [Zephyr: the twister pipeline](#zephyr-the-twister-pipeline)
- [Apache Mynewt](#apache-mynewt)
- [NuttX in Apptainer](#nuttx-in-apptainer)
- [Contiki-NG](#contiki-ng)
- [Evaluating on the cluster](#evaluating-on-the-cluster)
- [Layout](#layout)

---

## Requirements

| | |
|---|---|
| Python | 3.13 (the full evaluation ran on 3.13.13); packages in `requirements.txt` |
| Docker | only for the six older Docker NuttX instances (`docker/instances/`, not part of the evaluation): running, ~40 GB free |
| Apptainer | every project: 1.2+ with rootless `--fakeroot` builds; ~9 GB of shared images plus 2–5 GB per instance while it is built. With `cluster/`, all under `$SCRATCH/embedeval/`; scripts run on their own use `$EMBEDEVAL_WORK` (default `$SCRATCH/embedeval-twister`) |
| git | for cloning upstream repos during validation |
| gh (GitHub CLI) | for fetching and enriching pull requests in the pipeline |
| API key | for a hosted model; the locally served ones need a vLLM server instead (`scripts/serve_triage_model.sh`) |

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Put your API key in a `.env` file at the repo root:

```
ANTHROPIC_API_KEY=sk-ant-...
```

Recognised keys: `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`,
`TOGETHER_API_KEY`. The runner checks for the right one before starting and
exits early if it is missing, rather than failing partway through a run.

Note that mini-swe-agent *also* loads a global config of its own from outside
the repo — on macOS, `~/Library/Application Support/mini-swe-agent/.env`. It
prints the path at startup. If a key seems to work without being in your `.env`,
or a stale key keeps being used, that file is why.

Activate the venv before running anything. The commands below assume it is
active; a system Python will not have `minisweagent` and will fail only once a
run actually starts, not at `--dry-run`.

Images are large — a NuttX instance is several GB. Each project's shared base
images (Zephyr's per era, NuttX's, Mynewt's, RIOT's) are built automatically the
first time an instance needs them.

---

## Two halves of the project

These are deliberately separate and share no code:

- **`scripts/`** — *building* instances. Turns a PR into an Apptainer image (Docker
  only for the six older NuttX instances) and proves the image behaves correctly.
- **`harness/`** — *running* agents. Points a model at an image and grades what
  it produces.

You only need `scripts/` when adding or repairing instances. Day to day, you use
`harness/`.

For NuttX PR discovery and instance generation, see
[`docs/nuttx_pr_workflow.md`](nuttx_pr_workflow.md).

---

## Quick start

Run one agent on one instance and grade the result. NuttX (Apptainer; the
image is built from the recipe in `apptainer/instances/nuttx/`, on the
architecture its metadata's `host_arch` names):

```bash
# 1. build the image (the shared NuttX layer is built the first time)
python scripts/build_instances.py --instance nuttx__nuttx-11889-a2327

# 2. run the agent (no network inside the container)
python harness/run.py --instance nuttx__nuttx-11889-a2327 --model qwen38-nvfp4 -v

# 3. grade the patch it produced, in a fresh overlay
python harness/evaluate_patches.py --instance nuttx__nuttx-11889-a2327 --model qwen38-nvfp4
```

Zephyr (Apptainer): the same three steps. The instances are read from
`apptainer/instances/zephyr/`, and the image is built from the recipe there:

```bash
python scripts/build_instances.py --instance zephyr__zephyr-65697
python harness/run.py --instance zephyr__zephyr-65697 --model claude-opus-4-6 -v
python harness/evaluate_patches.py --instance zephyr__zephyr-65697 --model claude-opus-4-6
```

`-v` streams the agent's reasoning, commands, and output as it works. Without it
the run is silent until it finishes.

---

## Selecting instances

Every command takes the same three selection flags:

```bash
--instance zephyr__zephyr-65697    # one or more, space separated
--repo nuttx                       # every instance in one project
--all                              # all 526
```

Instance ids are `<project>__<project>-<PR>`, matching the directory names under
`apptainer/instances/<project>/` (`zephyr/`, `riot/`, `nuttx/` with ids
`nuttx__nuttx-<kernel PR>-a<apps PR>`, `mynewt/`, `contiki-ng/`) and
`docker/instances/` (the six older Docker NuttX ones). Use lowercase. `EMBEDEVAL_INSTANCES_DIR` points every command at another folder
instead -- `generated/`, say, to work on instances before they are promoted.

## Selecting models

Use the short name or the full LiteLLM name:

| short | full |
|---|---|
| `claude-opus-4-6` | `anthropic/claude-opus-4-6` |
| `gpt-5.4` | `openai/gpt-5.4` |
| `gemini-2.5-pro` | `gemini/gemini-2.5-pro` |
| `Qwen-3-coder` | `together_ai/Qwen/Qwen3-Coder-480B-A35B-Instruct-FP8` |
| `DeepSeek-V3` | `together_ai/deepseek-ai/DeepSeek-V3` |
| `qwen38-nvfp4` | `openai/qwen38-nvfp4` — local, served by `scripts/serve_triage_model.sh`; run the harness on the server's node |

Every profile in `triage/models.json` is a local model the same way, among them the four of
the evaluation (`minimax-m25-nvfp4-thinkfix`, `minimax-m2`, `glm-46-nvfp4`, `gpt-oss-120b`;
see [models.md](models.md)).

Add `--dry-run` to `run.py`, `evaluate_patches.py`, `build_instances.py`, or
`build_bases.py` to see what each *would* do without starting containers or
spending money.

---

## Where results go

```
<eval dir>/<model>/<project>/<PR>/
    patch.diff          the agent's changes
    trajectory.json     every message, command, and result
    run.json            how the run ended
    grade.json          pass, fail or not_run
```

`<eval dir>` is `outputs/` in the repository, `$SCRATCH/embedeval/eval` when
`SCRATCH` is set (on the cluster), or `EMBEDEVAL_EVAL_DIR`. `python
harness/results.py` gathers the folders into one table per project.

---

## How an instance works

A Docker instance (the six older NuttX ones in `docker/instances/`) holds four
things; an Apptainer NuttX one in `apptainer/instances/nuttx/` holds
`instance.def` instead of the Dockerfile, plus `validation.json`:

| file | purpose |
|---|---|
| `Dockerfile` | clones the repo at the pre-fix commit, configures, pre-builds |
| `test_patch.diff` | the tests the PR added, applied without the fix |
| `run_tests.sh` | installed as `run_tests`; exits 0 pass, 1 fail, 2 timeout |
| `metadata.json` | commits, problem statement, expected failing tests |

A Zephyr instance under `apptainer/instances/zephyr/` holds an Apptainer recipe
instead: `instance.def`, `instance.json` (board, scenario, twister options),
`run_tests.py` (runs twister for that one scenario and reports every test),
`test_patch.diff`, `metadata.json`, and `validation.json` -- the record that
it fails before the fix and passes after, with a fingerprint of the recipe it
validated. Only `scripts/promote_instance.py` writes there, and only for a
valid instance whose recipe still matches that fingerprint.

The agent is given the problem statement and a shell. It never sees the real
fix. Test files are protected — the runner diffs against `protected_paths` and
warns if the agent edited them, so it cannot pass by rewriting the test. For
Zephyr, RIOT, Mynewt, Contiki-NG and the Apptainer NuttX instances the PR's
tests are not in the agent's container at all (see
[Evaluating on the cluster](#evaluating-on-the-cluster)).

Grading happens in a **fresh container** (for Zephyr, a fresh overlay on the
image), not the one the agent worked in. Only
`patch.diff` crosses over, so nothing the agent left behind — a stale build
artifact, a running process, a modified test — can influence the result.

---

## Validating an instance

An instance is only useful if it **fails before the fix and passes after**.
`validate_instance.py` checks exactly that: it runs the tests on the base
commit, expects failure, applies the real upstream fix, and expects a pass.

```bash
python scripts/validate_instance.py nuttx__nuttx-11889-a2327 --determinism 5
python scripts/validate_instance.py zephyr__zephyr-65697
```

Run this on any instance you build or change. An instance that passes step 1 is
broken — it means the test cannot detect the bug, and every agent will score a
free pass on it. This is not theoretical: with `CONFIG_NDEBUG` set, ostest's
`ASSERT()`s compile away and 11889's test passed before the fix, which is why
every NuttX image sets `CONFIG_NDEBUG=n`. For NuttX the validator also checks,
before any test, that the image holds nothing of the fix or of either
repository's later history and has no network
([docs/nuttx_pr_workflow.md](nuttx_pr_workflow.md#what-the-agent-gets)).

---

## Zephyr: the twister pipeline

Zephyr instances are generated from merged PRs, never written by hand. On
Scholar, run the whole pipeline with `cluster/` -- prepare a run, submit one
Slurm job, review the report, promote -- as described in
[docs/running_on_scholar.md](running_on_scholar.md). The stages, run one
at a time (each script also takes `--run-dir DIR` to write into a run folder):

```bash
python scripts/filter_candidates.py fetch --since 2024-01-01 --until 2024-06-30
python scripts/filter_candidates.py filter          # hard filters
python scripts/filter_candidates.py enrich          # GitHub context + twister facts
python scripts/dry_run.py <pr>...                   # which scenario/board pairs can run
python scripts/triage_prs.py run --profile qwen38-nvfp4 --pr <pr>...   # model verdicts
python scripts/twister_pipeline.py --pr <pr>... --verdicts <dir>       # generate, build,
                                                    #   validate, promote, clean up
```

- **enrich** adds a `twister` block read from the PR's own commits: the
  suites and scenarios it changes, the board names valid at its base, and the
  Python, SDK and twister options of its era (`scripts/zephyr_env.py`).
- **dry run** asks twister's own filters which pairs can run, in seconds,
  with no SDK or modules. A PR with no runnable pair is rejected before triage.
- **triage** (`triage/prompts/zephyr.md`) picks one selected pair, writes the problem
  statement and the test lists.
- **generate → build → validate** turns a verdict into an Apptainer image
  layered on shared Python and SDK images for its era, then checks that
  `run_tests` fails as built and passes with the upstream fix. Work happens in
  `generated/` (not in git).
- **promote** copies a valid instance to `apptainer/instances/zephyr/`, the committed
  benchmark that evaluation runs on.

Builds and runs need a node where Apptainer can build; on Scholar, inside a
`spark-batch` job. How the stages, the model server and the cluster job fit
together: [docs/pipeline_internals.md](pipeline_internals.md).

---

## Apache Mynewt

The 61 promoted instances (`apptainer/instances/mynewt/`) build and run on Linux
x86_64 (historical native builds need multilib). The image holds mynewt-core at
the base commit with the PR's tests committed (history: that one commit,
fetched `--depth 1`); an agent run gets that repository with the PR's tests
taken out, and the problem statement.
It does not get the files the fix changed (SWE-bench's "oracle" setting), a
network (every container command runs in its own network namespace:
`scripts/mynewt_network.py`), the fix's history, or the newt sources (they hold
a later mynewt-core snapshot). Validation checks this on every image before any
test runs (`scripts/mynewt_leakcheck.py`), and promotion requires a clean record.

```bash
python scripts/build_instances.py --instance mynewt__mynewt-3680
python scripts/validate_instance.py mynewt__mynewt-3680 --determinism 5
python harness/run.py --instance mynewt__mynewt-3680 --model <model> -v
python harness/evaluate_patches.py --instance mynewt__mynewt-3680 --model <model>
```

On Scholar, campaigns and revalidations run through `cluster/` (triage on
Spark, validation on the x86 `cpu` partition):
[docs/running_on_scholar.md, section 11](running_on_scholar.md#11-mynewt-runs).
Evaluating a model on the 61 instances is one `sbatch`
of `cluster/jobs/eval_mynewt.sbatch` (a model server on Spark, the agents
on `cpu`; [evaluation.md](evaluation.md)):

```bash
sbatch --export=NONE,EVAL_MODEL=qwen38-nvfp4 \
    -o $SCRATCH/embedeval/eval/logs/%x-%j.out cluster/jobs/eval_mynewt.sbatch
```

The [Mynewt triage document](../triage/prompts/mynewt.md) is the triage model's
instructions. Validation records baseline diagnostics, then requires a failure
attributable to the selected production change and a pass with that change
applied; runtime, compile, configuration and dependency failures have separate
evidence rules, and a generic build error or timeout is not a regression oracle.
A compile oracle accounts for every error of the before-build: when the tests
need several functions the fix adds (or turns on, behind a configuration macro
the fix changes), the generator lists each one. `run_tests` builds with
`newt test -j 1`, so a failing build reports the same errors in every run.

## NuttX in Apptainer

NuttX instances are Apptainer recipes (metadata `"runtime": "apptainer"`),
built natively on the host -- on Scholar, ARM64 Spark nodes or x86 CPU nodes,
as the instance's `host_arch` says. A recipe is rendered again from its own
files with the current templates by `--instance` (as
`cluster/prepare.py --instances` does for a revalidation):

```bash
python scripts/render_nuttx_instance.py --out generated \
    --instance apptainer/instances/nuttx/nuttx__nuttx-11889-a2327

# inside a spark-batch job; local clones instead of GitHub, if you have them
export EMBEDEVAL_INSTANCES_DIR=generated
export EMBEDEVAL_NUTTX_CLONE=/scratch/scholar/$USER/repos/nuttx.git
export EMBEDEVAL_NUTTX_APPS_CLONE=/scratch/scholar/$USER/repos/nuttx-apps.git
python scripts/build_instances.py --instance nuttx__nuttx-11889-a2327
python scripts/validate_instance.py nuttx__nuttx-11889-a2327 --determinism 5
python harness/run.py --instance nuttx__nuttx-11889-a2327 --model <model>
python harness/evaluate_patches.py --instance nuttx__nuttx-11889-a2327 --model <model>
```

- **Images** (`templates/nuttx/apptainer/`): `base.def` is the shared layer
  (Ubuntu 24.04 and sim:nsh's tools, built once, named by a hash of its
  recipe); `instance.def` adds the kernel and apps, each a depth-1
  repository of its base commit alone, configured for ostest, with the test
  patch. Both go under the work root (`scripts/apptainer_util.py`), as
  Zephyr's do.
- **Validation** checks the image for leaks, then builds and runs ostest in
  one overlay (the before state N times with `--determinism N`, each in a
  fresh overlay), and writes `validation.json`. Grading builds, then runs
  `run_tests`, in a fresh overlay. Every container command runs without a
  network.
- **apps/** is kept out of the kernel's git in the image, so the agent's patch
  holds kernel changes only. (Under Docker, `git add -A` picks up the nested
  apps repository as a submodule entry.)
- **Old kernels on ARM64.** sim on an ARM64 host needs a kernel from
  2022-02-02 on. Kernels from 2023-07-17 to 2023-11-17 lack the ARM64 table in
  `sim_tcbinfo.c` and do not build; the image backports it from upstream
  (`sim_tcbinfo_arm64.patch`) and commits it before the agent starts, so it is
  never part of a patch.
- **Not every instance carries over to ARM64**; each is validated, and
  evaluated, on its `host_arch` only. 14152's fix is in the x86 setjmp code,
  so on ARM64 its test passes before the fix; kernels from before the 2023-07
  fork rework (c33d1c9c97) crash in the ARM64 sim's vfork().
- **Speed.** Builds in an overlay on `/scratch` are slower than in a plain
  directory: a full sim:nsh build takes about two minutes, an ostest run
  about two.
- **Evaluating a model** on the 29 instances takes two `sbatch` submissions
  with the same `EVAL_MODEL`, one per architecture
  (`cluster/jobs/eval_nuttx.sbatch` for the 18 aarch64 instances,
  `eval_nuttx_x86.sbatch` for the 11 x86_64 ones); see
  [docs/nuttx_pr_workflow.md](nuttx_pr_workflow.md#evaluating-a-model).
  The six Docker instances in `docker/instances/` are not part of it.

## Contiki-NG

The promoted instances (`apptainer/instances/contiki-ng/`) build and run on
Linux x86_64 with Apptainer. An agent run gets the problem statement and the
repository at the base commit without the PR's tests; not the fix, its history,
the fail-to-pass lists, or a network (every agent, validation and grading
command runs with `--net --network none`). Validation checks that on each image
before any test runs (`scripts/contiki_ng_leakcheck.py`) and requires five
identical runs of the unfixed code.

```bash
python scripts/build_instances.py --instance contiki-ng__contiki-ng-3246
python scripts/validate_instance.py contiki-ng__contiki-ng-3246
python harness/run.py --instance contiki-ng__contiki-ng-3246 --model <model> -v
python harness/evaluate_patches.py --instance contiki-ng__contiki-ng-3246 --model <model>
```

`<model>` is a hosted model or a profile of `triage/models.json` served at
`EMBEDEVAL_LOCAL_API_BASE`. On Scholar, triage and validation go through
`cluster/`
([docs/running_on_scholar.md, section 12](running_on_scholar.md#12-contiki-ng-runs)),
and evaluating a model on the 37 instances is one `sbatch` of
`cluster/jobs/eval_contiki_ng.sbatch`
([evaluation.md](evaluation.md)).
The [Contiki-NG triage document](../triage/prompts/contiki-ng.md) is the triage
model's instructions.

---

## Evaluating on the cluster

On Scholar a model is evaluated on a whole project with one `sbatch` of a
job file, `cluster/jobs/eval_<project>.sbatch` (NuttX has two,
`eval_nuttx.sbatch` and `eval_nuttx_x86.sbatch`), whose header comment lists
its settings. Every project runs under the same rules: 250 steps and 120
minutes per run, no network, a repository with exactly one commit of history,
and the PR's tests hidden from the agent, which has a `run_tests` that runs the
tests it names (`EMBEDEVAL_HIDE_TESTS=0` turns hiding off for a local run). Only
a run the agent submitted is tested; an infrastructure error is retried once and
then recorded as `not_run`, not as a fail. A local `harness/run.py` run follows
the same rules.

Mynewt, NuttX and Contiki-NG images are not published: a worker builds each
instance's image inside the job, before its run, and removes it after grading.
Each of those instances runs on one architecture only (Mynewt and Contiki-NG:
x86_64; NuttX: 18 aarch64 and 11 x86_64). The six NuttX instances in
`docker/instances/` are not part of cluster
evaluation and have no hidden tests. Settings, results and what is hidden:
[docs/evaluation.md](evaluation.md).

The [evaluation results](../results/README.md) cover 220 problems from all five
projects for each of the four models; the tables are in
[results/report.md](../results/report.md).

---

## Layout

```
harness/            run.py, evaluate_patches.py, paths.py, projects.py,
                    apptainer_env.py (Zephyr agent environment), eval_worker.py,
                    results.py, hidden_tests.py (the cluster evaluation)
cluster/            the pipeline on Scholar: config, setup.py, prepare.py,
                    submit.py, node_worker.py, report.py; templates/ holds the
                    job templates submit.py fills in, jobs/ the job files you
                    submit yourself (jobs/eval_*.sbatch: the evaluations)
docs/               the documentation (docs/README.md lists it)
triage/             models.json (model profiles), prompts/ (the triage model's
                    instructions), gold/ (the gold sets), reviewed/ (hand-
                    reviewed recipes), ga/ (NuttX prompt tuning); per project
scripts/            Zephyr pipeline: filter_candidates.py, zephyr_env.py,
                    dry_run.py, triage_prs.py, generate_instance.py,
                    build_instances.py, validate_instance.py, twister_pipeline.py, ...
                    Docker side: build_bases.py, build_config.py
templates/zephyr/   Apptainer recipes, run_tests, lookup tables
docker/bases/       Docker base images (NuttX, RIOT)
docker/instances/   the six Docker NuttX instances (not part of the evaluation)
apptainer/instances/  the benchmark: validated instances (recipes; images are
                    built from them), one folder per project: zephyr/, riot/,
                    nuttx/, mynewt/ and contiki-ng/
generated/          Zephyr instances being generated and validated (not in git)
outputs/            local agent runs and grades
results/            the full evaluation: every run's grade, record and patch; report.md, charts
```

Two files carry the per-project differences, and they are the first place to
look when something behaves differently across RTOSes:

- **`harness/projects.py`** — prompts, build and test commands, protected paths,
  cleanup behaviour. Instance `metadata.json` overrides these per instance.
- **`scripts/build_config.py`** — Docker base images, build arguments,
  platform (NuttX and RIOT).
- **`templates/zephyr/apptainer/`** — the Zephyr image recipes and `run_tests`.

Adding a fourth RTOS means adding an entry to each, not writing a new runner.
