# docs/

| Document | What it covers |
|---|---|
| [guide.md](guide.md) | setting up, and everyday use: building an instance, running an agent, grading, each project's details |
| [running_on_scholar.md](running_on_scholar.md) | making benchmark instances from merged PRs on Purdue's Scholar cluster: setup, runs, results, promotion; Mynewt and Contiki-NG runs |
| [pipeline_internals.md](pipeline_internals.md) | how that pipeline works, for developers changing it |
| [evaluation.md](evaluation.md) | evaluating a model: the job files, the rules every run follows, what is hidden from the agent, and how `results/` is compiled |
| [models.md](models.md) | the four evaluated models: profiles, output repairs, serving them with vLLM, node layouts, what kept the runs reliable |
| [nuttx_pr_workflow.md](nuttx_pr_workflow.md) | NuttX: how a kernel fix and an apps test become one instance |
| [nuttx_qemu.md](nuttx_qemu.md) | NuttX instances that run on the QEMU board instead of the simulator |

The instructions the triage model gets, one per project, are not here but in
[`triage/prompts/`](../triage/prompts/): the scripts read them from there. The evaluation's
results are in [`results/`](../results/README.md).
