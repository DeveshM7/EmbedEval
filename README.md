# EmbedEval

**A benchmark of real bug fixes and features in embedded C, for evaluating LLM coding agents.**

Each problem is a real merged pull request from one of five open-source real-time operating
systems: Zephyr, RIOT, NuttX, Apache Mynewt and Contiki-NG. The agent gets the project's code
from just before the pull request, plus a description of what to change, and has to write the
change itself. It is graded by the tests that pull request added, which the agent never sees.
Everything builds with the real toolchains and runs the real tests, so a patch only counts if
the firmware builds and the tests pass.

## Results

Four open-weight models, run on 220 problems (one run each, 880 runs):

![Pass rate on this benchmark vs SWE-bench Verified](results/charts/pass_rates_vs_swebench.png)

| Model | Zephyr (50) | RIOT (43) | NuttX (29) | Mynewt (61) | Contiki-NG (37) | **All 220** | SWE-bench Verified |
|---|---:|---:|---:|---:|---:|---:|---:|
| MiniMax M2.5 | 72.0% | 55.8% | 65.5% | 65.6% | 35.1% | **60.0%** | 75.8% |
| MiniMax M2 | 58.0% | 51.2% | 55.2% | 47.5% | 32.4% | **49.1%** | 61.0% |
| GLM 4.6 | 50.0% | 46.5% | 48.3% | 39.3% | 32.4% | **43.2%** | 55.4% |
| gpt-oss-120b | 40.0% | 41.9% | 41.4% | 45.9% | 35.1% | **41.4%** | 52.6% |

Every model scores 11 to 16 points below its published SWE-bench Verified score, and the
ranking is the same. Our problems are larger: the median reference fix changes 88 lines in
3 files. Pass rates fall from 56-77% on the smallest third of the problems to 26-40% on the
largest.

- **All tables** (the dataset, pass rates, pass rates by fix size, steps and time):
  [results/report.md](results/report.md)
- **Every run's grade, record and patch**, how the runs were set up, and the sources of the
  SWE-bench Verified scores: [results/](results/README.md)
- **Every run's full trajectory** (Zephyr, RIOT, NuttX) and the job logs: the release
  [results-2026-11-23](https://github.com/DeveshM7/EmbedEval/releases/tag/results-2026-11-23)
- Regenerate the tables and charts from the committed records:
  `python scripts/compile_results.py` and `python scripts/plot_pass_rates.py`.

## The benchmark

| Project | Problems | Evaluated | Tests run on |
|---|---:|---:|---|
| [Zephyr](https://github.com/zephyrproject-rtos/zephyr) | 203 | 50 (sample) | twister, on QEMU and native boards |
| [RIOT](https://github.com/RIOT-OS/RIOT) | 190 | 43 (sample) | RIOT's native boards (32- and 64-bit) |
| [NuttX](https://github.com/apache/nuttx) | 29 | 29 | ostest, on the simulator and QEMU (18 ARM64, 11 x86_64) |
| [Apache Mynewt](https://github.com/apache/mynewt-core) | 61 | 61 | `newt test` on the native BSP |
| [Contiki-NG](https://github.com/contiki-ng/contiki-ng) | 37 | 37 | native unit tests and Cooja network simulations |

The Zephyr and RIOT samples are stratified by change type and code area
([scripts/sample_problems.py](scripts/sample_problems.py)); the lists of evaluated problems
are in [eval-sets/](eval-sets/).

### How a problem works

- **What the agent gets:** a container with the repository at the commit before the fix (one
  commit of history, nothing later), a problem statement, a shell, and a `run_tests` command
  for tests it names. No network, and none of the pull request's own tests.
- **Limits:** 250 steps, 2 hours, and 15 minutes per command
  ([mini-SWE-agent](https://github.com/SWE-agent/mini-swe-agent) 2.4.6, bash only).
- **Grading:** only the agent's patch is carried into a fresh container, where the pull
  request's tests are added and run. The run passes if the patch applies, the code builds and
  those tests pass.

### How the problems were made

1. **Find candidates:** merged pull requests that change code and add or change tests.
2. **Triage with an LLM:** decide whether the pull request makes a fair problem, pick the
   tests that check it, and write the problem statement
   ([triage/prompts/pr_triage.md](triage/prompts/pr_triage.md); per project:
   [RIOT](triage/prompts/riot_triage.md), [NuttX](triage/prompts/nuttx_apps_triage.md),
   [Mynewt](triage/prompts/mynewt_triage.md), [Contiki-NG](triage/prompts/contiki_ng_triage.md)).
3. **Build and validate:** build a container image for the problem and keep it only if the
   tests fail before the fix and pass after it, the same way every time, with no trace of the
   fix in the image.
4. **Check the statement:** make sure the problem statement asks for what the tests check,
   without giving the fix away.

Validated Zephyr and RIOT images are published as public packages:
[embedeval-zephyr](https://github.com/users/DeveshM7/packages/container/package/embedeval-zephyr),
[embedeval-riot](https://github.com/users/DeveshM7/packages/container/package/embedeval-riot)
and [embedeval-zephyr-gitlayer](https://github.com/users/DeveshM7/packages/container/package/embedeval-zephyr-gitlayer).
NuttX, Mynewt and Contiki-NG images are built from their recipes when needed.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# build one problem's image, run an agent on it, grade its patch
python scripts/build_instances.py   --instance zephyr__zephyr-65697
python harness/run.py               --instance zephyr__zephyr-65697 --model <model> -v
python harness/evaluate_patches.py  --instance zephyr__zephyr-65697 --model <model>
```

Building needs Apptainer (Docker for a few older instances). `<model>` is a hosted model
(an API key in `.env`) or a local model profile from [triage/models.json](triage/models.json).
Setup, every option and each project's details: [docs/guide.md](docs/guide.md).

On Purdue's Scholar cluster, generating problems and evaluating a model are each one Slurm
job: [docs/running_on_scholar.md](docs/running_on_scholar.md).

## Where things are

| Path | What |
|---|---|
| [`harness/`](harness/) | running agents and grading them (`run.py`, `evaluate_patches.py`, `hidden_tests.py`) |
| [`scripts/`](scripts/) | building, validating and publishing problems; compiling the results |
| [`cluster/`](cluster/) | the pipeline and the evaluation jobs on Scholar |
| [`apptainer/instances/`](apptainer/instances/) | the problems, one folder per project (`zephyr/`, `riot/`, `nuttx/`, `mynewt/`, `contiki-ng/`) and one folder per problem in it, with its recipe, tests, metadata and validation record |
| [`triage/`](triage/) | model profiles (`models.json`) and the triage reference sets |
| [`eval-sets/`](eval-sets/) | the evaluated problems, their reference-fix sizes and the SWE-bench Verified scores |
| [`results/`](results/) | the full evaluation's results |
| [`docs/`](docs/) | the detailed guide, the triage instructions and the cluster documentation |
