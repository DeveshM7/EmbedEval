# triage/

What the triage model needs: who it is, what it is told, and the answers it is scored
against. Triage is the pipeline step where a served open-weight model reads a merged pull
request and decides whether it makes a fair benchmark problem, picks the tests that check it,
and writes the problem statement. Every per-project file is named after the project, as in
`apptainer/instances/<project>/`: `zephyr`, `riot`, `nuttx`, `mynewt`, `contiki-ng`.

| Path | What | Read by |
|---|---|---|
| `models.json` | the profiles of the locally served models: the triage model (`qwen38`, `qwen38-nvfp4`) and the four evaluated ones (`docs/models.md`) | `scripts/serve_triage_model.sh`, `harness/run.py`, the triage scripts |
| `prompts/<project>.md` | the triage model's instructions for each project | `scripts/triage_prs.py` (Zephyr, Contiki-NG), `scripts/riot_triage.py`, `scripts/triage_nuttx_prs.py`, `scripts/triage_mynewt_prs.py` |
| `gold/<project>.json` | the gold set: hand-decided verdicts that triage runs are scored against | the same scripts (`eval` / `--gold`), `scripts/nuttx_ga.py` |
| `reviewed/mynewt/`, `reviewed/nuttx/` | hand-reviewed recipes of the first Mynewt and NuttX instances; the gold sets cite them as sources | (records; no script reads them) |
| `ideal_verdicts/` | hand-written Zephyr verdicts that stand in for the model when the twister pipeline is tested on its own (see its README) | `scripts/twister_pipeline.py --verdicts`, `scripts/generate_instance.py --triage` |
| `ga/` | NuttX prompt tuning: the base prompt, the rules a search combines, and the tuned versions (`individuals/<sha>/`; `68660ee811` is the one adopted, identical to `prompts/nuttx.md`) | `scripts/nuttx_ga.py` |

Triage runs write their results to `triage/runs/`, `triage/nuttx_runs/` and
`triage/mynewt_runs/` (not in git).
