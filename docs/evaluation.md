# Evaluating models

How a model is evaluated on the benchmark: one Slurm job per model and project, the rules every
run follows, where the results go, and what the agent can and cannot see. How the four evaluated
models are served (profiles, repairs, node layouts): [models.md](models.md). The results of the
full evaluation, and how they are compiled: [results/](../results/README.md).


An evaluation runs one model on every instance of one project and grades each
patch. It is one `sbatch` of a job file in `cluster/jobs/`, not a phase of `submit.py`;
every project has its own runner, and all follow the same rules.

| Project | Runner | Shape | Instances |
|---|---|---|---|
| Zephyr | `cluster/jobs/eval_zephyr.sbatch` | `spark-batch` nodes (`-N`), each serves the model and runs its agents (`scripts/eval_zephyr_node.sh`) | every one |
| RIOT | `cluster/jobs/eval_riot.sbatch` | one heterogeneous job: model servers on `spark-batch`, agents on `cpu` (`scripts/eval_riot_server.sh`, `eval_riot_agents.sh`) | every one |
| Mynewt | `cluster/jobs/eval_mynewt.sbatch` | heterogeneous, as RIOT (`scripts/eval_mynewt_server.sh`, `eval_mynewt_agents.sh`) | 61, all x86_64 |
| NuttX, aarch64 | `cluster/jobs/eval_nuttx.sbatch` | `spark-batch` nodes, as Zephyr (`scripts/eval_nuttx_node.sh`) | 18 |
| NuttX, x86_64 | `cluster/jobs/eval_nuttx_x86.sbatch` | heterogeneous, as RIOT (`scripts/eval_nuttx_x86_server.sh`, `eval_nuttx_x86_agents.sh`) | 11 |
| Contiki-NG | `cluster/jobs/eval_contiki_ng.sbatch` | heterogeneous, as RIOT (`scripts/eval_contiki_ng_server.sh`, `eval_contiki_ng_agents.sh`) | 38, all x86_64 |

The header comment of each template is the reference for its command line and
settings. Submit from the repository, with `--export=NONE` and the model:

```bash
# Zephyr, NuttX aarch64: one node serves the model and runs the agents; -N nodes
sbatch -N 10 --export=NONE,EVAL_MODEL=qwen38-nvfp4 \
    -o $SCRATCH/embedeval/eval/logs/%x-%j.out cluster/jobs/eval_nuttx.sbatch

# RIOT, Mynewt, NuttX x86_64, Contiki-NG: one server and one cpu node (4 agents)
sbatch --export=NONE,EVAL_MODEL=qwen38-nvfp4 \
    -o $SCRATCH/embedeval/eval/logs/%x-%j.out cluster/jobs/eval_mynewt.sbatch

# more of each: sizes per component, separated by ":" (3 servers, 1 cpu node of 48 cores)
sbatch --export=NONE,EVAL_MODEL=qwen38-nvfp4 -N 3 : -N 1 -c 48 --export=NONE,EVAL_MODEL=qwen38-nvfp4 \
    -o $SCRATCH/embedeval/eval/logs/%x-%j.out cluster/jobs/eval_mynewt.sbatch
```

A heterogeneous job counts as one job against the account's limit. The Spark
component serves the model on the cluster network behind an API key made for
the job; the `cpu` component runs `EVAL_AGENTS` agents per server. Before any
agent starts, it checks that the server answers with the key, refuses a
request without it, and cannot be reached from inside an agent's container; a
failed check stops the job, which then does not resubmit itself
(`checks-failed` in the job's log folder).

In the Mynewt and Contiki-NG runners a server takes the profile's `nodes`
Spark nodes (`triage/models.json`; 1 if absent), so the Spark component's `-N`
is servers x nodes; a `-N` that is not a multiple stops the job at once, and
it is not resubmitted. The four evaluation models: MiniMax M2.5 2 nodes,
MiniMax M2 and GLM 4.6 3, gpt-oss-120b 1; agents per server (`EVAL_AGENTS`) 2
for the two MiniMax models, 3 for GLM 4.6 and gpt-oss-120b, with 4 `cpu` cores
per agent (one GLM server: `-N 3 : -N 1 -c 12`). A 3-node server takes 25 to 40 minutes
to load; the agents wait 10 minutes longer than `EVAL_SERVER_WAIT_MIN`.

The Contiki-NG runner can also serve on `spark-interactive` (76 nodes, but a
job gets at most 60 GB and 20 cores of each), where a model needs about twice
the nodes at a lower GPU memory share. `EVAL_NODES_PER_SERVER` sets the nodes
per server (default: the profile's `nodes`; the Spark `-N` must be a multiple
of it, as above) and `EVAL_GPU_MEMORY` the share, from main's layouts
([models.md](models.md), section 4):
MiniMax M2.5 6 nodes at 0.42, MiniMax M2 8 at 0.38, GLM 4.6 10 at 0.38;
gpt-oss-120b stays on `spark-batch`. Give the Spark part `-p spark-interactive
--mem-per-cpu=6000M --cpus-per-task=10`, not `--mem`: next to the template's
own `--mem-per-cpu`, sbatch refuses it ("--mem, --mem-per-cpu, and
--mem-per-gpu are mutually exclusive"). A resubmission keeps the Spark part's
`-p`, `-x`, `-t`, cores and memory per core, and `EVAL_NODES_PER_SERVER`.
Nodes scholar-k054 and scholar-k055 froze in main's runs: exclude them with
`-x`. Two servers of each model, with the agents per server above:

```bash
L=$SCRATCH/embedeval/eval/logs/%x-%j.out
I=(-p spark-interactive --mem-per-cpu=6000M --cpus-per-task=10 -x "scholar-k[054,055]")
E=NONE,EVAL_MODEL=minimax-m25-nvfp4-thinkfix,EVAL_AGENTS=2,EVAL_NODES_PER_SERVER=6,EVAL_GPU_MEMORY=0.42
sbatch "${I[@]}" -N 12 --export=$E : -N 1 -c 16 --export=$E -o $L cluster/jobs/eval_contiki_ng.sbatch
E=NONE,EVAL_MODEL=minimax-m2,EVAL_AGENTS=2,EVAL_NODES_PER_SERVER=8,EVAL_GPU_MEMORY=0.38
sbatch "${I[@]}" -N 16 --export=$E : -N 1 -c 16 --export=$E -o $L cluster/jobs/eval_contiki_ng.sbatch
E=NONE,EVAL_MODEL=glm-46-nvfp4,EVAL_AGENTS=3,EVAL_NODES_PER_SERVER=10,EVAL_GPU_MEMORY=0.38
sbatch "${I[@]}" -N 20 --export=$E : -N 1 -c 24 --export=$E -o $L cluster/jobs/eval_contiki_ng.sbatch
```

Settings go in `--export` (repeat them after `:` for a heterogeneous job):

| Setting | Default | Meaning |
|---|---|---|
| `EVAL_MODEL` | required | a model `harness/paths.py` knows, served from its profile in `triage/models.json` |
| `EVAL_AGENTS` | 4 | agents per server |
| `EVAL_NODES_PER_SERVER` | the profile's `nodes` | Spark nodes per server (Contiki-NG) |
| `EVAL_GPU_MEMORY` | 0.80 (heterogeneous runners), 0.70 (`eval_zephyr.sbatch`, `eval_nuttx.sbatch`: the node also builds) | share of GPU memory for the server |
| `EVAL_MAX_MODEL_LEN` | the profile's `max_model_len`, else 262144 (NuttX: 262144) | the server's context |
| `EVAL_SERVER_WAIT_MIN` | 40 | minutes a model server may take to start (Mynewt, Contiki-NG) |
| `EVAL_INSTANCES` | all of the project | a file of instance ids, for a trial |
| `EVAL_TIME_LIMIT` | 120 | minutes per agent run |
| `EVAL_MARGIN` | 60 | minutes before the job's end after which no new PR is taken |
| `EVAL_MAX_JOBS` | 6 | jobs in all, counting resubmissions |
| `EVAL_KEEP_IMAGES` | 0 | 1: keep instance images after grading |
| `EMBEDEVAL_EVAL_DIR` | `$SCRATCH/embedeval/eval` | where results go (a test, say) |

Mynewt takes `EMBEDEVAL_MYNEWT_CLONE` (a local mynewt-core clone for the image
builds; else GitHub), NuttX `EMBEDEVAL_NUTTX_CLONE` and
`EMBEDEVAL_NUTTX_APPS_CLONE`, Contiki-NG `EMBEDEVAL_CONTIKI_NG_IMAGE` (the
current CI image, if it is not under `<shared>/images`). `-t` gives a shorter
job; it is kept on resubmission.

## 1. The rules

Every project is evaluated the same way:

- **Limits.** 250 steps and 120 minutes per run, and no network in the
  container. The agent's run ends at the first limit it reaches; the 120
  minutes are the agent's run alone, not the image build before it or the
  grading after it.
- **History.** The repository the agent works in has exactly one commit.
- **Hidden tests.** The agent works without the PR's tests (section 4);
  grading still runs them, in a fresh overlay of the image, with the image's
  own `run_tests`.
- **Only a submitted run is tested.** A run that ends any other way (step
  limit, time cap, context overflow) is a fail.
- **Infrastructure errors** (a failed image build, a model server that went
  away) are retried once; after that the PR is `not_run`, never a fail.
- **One queue.** Every worker of every job takes PRs from
  `<eval dir>/<model>/claims/<project>.json`, so any number of nodes and jobs
  work on one model's evaluation; a PR is finished once its `grade.json`
  exists. No worker takes a new PR in the last `EVAL_MARGIN` minutes of a job;
  a run still going at the job's end is saved and recorded as cut off, and the
  next job runs it again. While PRs are left (and the checks passed), a job
  submits itself again, up to `EVAL_MAX_JOBS` jobs. The same `sbatch` command,
  run again, takes up where a stopped evaluation left off.

## 2. Where the results are

```
<eval dir>/<model>/<project>/<PR>/
    patch.diff          the agent's changes
    trajectory.json     every message, command, and result
    run.json            how the run ended (steps, time, exit status, infrastructure error)
    grade.json          pass, fail or not_run
<eval dir>/<model>/claims/<project>.json     the queue
<eval dir>/<model>/logs/<project>/job-<id>/  one folder per job: server and worker logs
```

`<eval dir>` is `$SCRATCH/embedeval/eval` on the cluster, `outputs/` in the
repository elsewhere, or `EMBEDEVAL_EVAL_DIR`. A NuttX PR paired with an apps
PR is `<kernel PR>-a<apps PR>`. The table, one row per model and project:

```bash
python harness/results.py                                         # every model and project found
python harness/results.py --model qwen38-nvfp4 --project nuttx    # one
python harness/results.py --runs --csv results.csv                # a row per run
```

It counts graded runs (pass, fail, not run), how they ended, and the median
time and steps; an instance with no grade yet is "to do".

The [completed Mynewt evaluation](../results/README.md) includes all 244 final
run records, grades, and patches. The [task list](../eval-sets/mynewt.txt)
records the 61 instances evaluated for each model. The
[completed Contiki-NG evaluation](../results/report.md)
includes all 148 final run records, grades, and patches, and its
[task list](../eval-sets/contiki-ng.txt) records the 37 instances.

## 3. Mynewt, NuttX and Contiki-NG: images built in the job

The images of these projects are not published to the registry. Each worker
builds the instance's image just before its run (`harness/eval_images.py`,
which runs `scripts/build_instances.py`) and, unless `EVAL_KEEP_IMAGES=1`,
removes it, its overlays and its sandboxes after the PR is graded, so the
images of a whole project never have to fit on scratch at once. The shared
base image of the project is built once, under a lock, the first time a job
needs it (the `cpu` side's checks use it), and is kept.

What this costs: the build runs inside the job, before the agent starts, once
per instance and again for every retry; it counts against the job's time and
not against the 120-minute run cap. A build is capped at 60 minutes (Mynewt,
NuttX) or 120 (Contiki-NG). A build that fails or hits its cap is an infrastructure error (section 1). Zephyr and
RIOT images are pulled from the registry instead.

Each of these instances is built for one architecture and is taken only by a
job of that architecture; the others stay "to do" in the table until a job of
theirs has run (`python harness/eval_set.py summary --project nuttx --model
qwen38-nvfp4` lists the counts). Mynewt (61) and Contiki-NG (37) are
all x86_64. NuttX has 18 aarch64 and 11 x86_64 instances, so **a NuttX
evaluation is two submissions**, `eval_nuttx.sbatch` for the aarch64 ones and
`eval_nuttx_x86.sbatch` for the x86_64 ones, with the same `EVAL_MODEL`. They
share one queue and one results tree, and each resubmits itself only while
instances of its own architecture are left.

The heterogeneous runners (Mynewt, NuttX x86_64, Contiki-NG, and RIOT) run
their `cpu` side with the Python environment that `python cluster/setup_riot.py`
creates, `$EMBEDEVAL_SHARED/riot/venv/bin/python` (`EMBEDEVAL_SHARED` defaults
to `/scratch/scholar/$USER/embedeval/shared`); the job stops at its first check
if it is missing. The same script also clones RIOT and pulls RIOT's build
images, which the other projects do not use. The Spark side of every runner
uses the repository's `.venv`.

## 4. What is hidden from the agent

For Zephyr, RIOT, Mynewt, Contiki-NG and NuttX instances that are Apptainer
images, `harness/hidden_tests.py` removes the PR's tests in the run's own
overlay before the agent starts (the image is never changed):

- the PR's test changes in `/testbed` (for NuttX, in `/testbed/apps`), and
  their build output and entries in the ctags index;
- the test diff the image was built from, and the test names in the image's
  runner settings (for NuttX, the runner's list of test banners);
- the repository's history, which becomes one commit (for Mynewt, whose images
  commit the PR's tests, after they are taken out of the tree);
- `run_tests`, which is replaced by one that builds and runs the tests the
  agent names, on the same board and with the same code
  (`harness/agent_run_tests/`; NuttX runs the whole ostest suite and can
  require named tests to have run).

The task message is the problem statement only. Only the part of the test diff
under the instance's protected paths is hidden: a file of it outside them
(Mynewt's test support in a production file) stays as the image has it.
`EMBEDEVAL_HIDE_TESTS=0` turns hiding off for a local run.

## 5. What is not covered

The six NuttX instances in `docker/instances/` (Docker images) are not part of
a cluster evaluation and their tests are not hidden. `harness/results.py` does not count either.

## 6. From runs to the report

A finished evaluation leaves one folder per run under `<eval dir>/<model>/<project>/<PR>/`
(section 2). For the report, each run's `grade.json`, `run.json` and `patch.diff` are copied into
`results/<profile>/<project>/<problem>/`, and two scripts read only those committed files:

```bash
python scripts/compile_results.py     # results/summary.csv, results/report.md, results/charts/*.svg
python scripts/plot_pass_rates.py     # results/charts/pass_rates_vs_swebench.png
```

`scripts/reference_fixes.py` records each problem's reference-fix size
(`eval-sets/reference_fixes.csv`), and `eval-sets/swebench_verified.csv` holds the published
SWE-bench Verified scores with their sources. `python scripts/compile_results.py --check` tells
whether the committed tables and charts are up to date.
