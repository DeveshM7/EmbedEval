#!/usr/bin/env python3
"""
Plot each model's overall pass rate on this benchmark next to its SWE-bench Verified score.

    python scripts/plot_pass_rates.py      # writes results/charts/pass_rates_vs_swebench.{png,svg}

Inputs (both committed):
    results/summary.csv               one row per run (scripts/compile_results.py)
    eval-sets/swebench_verified.csv   each model's SWE-bench Verified score and its source

A model's pass rate is its passed runs over all its runs (one per problem). The files carry
no timestamps, so the same inputs give the same bytes. Needs matplotlib.
"""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SUMMARY = ROOT / "results" / "summary.csv"
REFERENCE = ROOT / "eval-sets" / "swebench_verified.csv"
OUT = ROOT / "results" / "charts" / "pass_rates_vs_swebench"

# Display order and names (the profiles in triage/models.json).
MODELS = [("minimax-m25-nvfp4-thinkfix", "MiniMax M2.5"), ("minimax-m2", "MiniMax M2"),
          ("glm-46-nvfp4", "GLM 4.6"), ("gpt-oss-120b", "gpt-oss-120b")]
OURS_COLOUR, THEIRS_COLOUR = "#2a6fb0", "#a9a9a9"


def overall_pass_rates() -> tuple[dict[str, float], int]:
    passed: dict[str, int] = {}
    total: dict[str, int] = {}
    for row in csv.DictReader(open(SUMMARY)):
        m = row["model"]
        total[m] = total.get(m, 0) + 1
        passed[m] = passed.get(m, 0) + (row["grade"] == "pass")
    problems = {total[m] for m, _ in MODELS}
    if len(problems) != 1:
        raise SystemExit(f"the models ran different numbers of problems: {total}")
    return {m: 100 * passed[m] / total[m] for m, _ in MODELS}, problems.pop()


def main() -> None:
    ours, n = overall_pass_rates()
    ref = {r["profile"]: float(r["score"]) for r in csv.DictReader(open(REFERENCE))}

    plt.rcParams.update({"font.size": 11, "svg.hashsalt": "embedeval"})
    fig, ax = plt.subplots(figsize=(8, 4.8), dpi=150)
    x = range(len(MODELS))
    w = 0.38
    bars_ours = ax.bar([i - w / 2 for i in x], [ours[m] for m, _ in MODELS], w,
                       color=OURS_COLOUR, label=f"This benchmark: embedded C ({n} problems, 5 projects)")
    bars_ref = ax.bar([i + w / 2 for i in x], [ref[m] for m, _ in MODELS], w,
                      color=THEIRS_COLOUR, label="SWE-bench Verified (published)")
    for bars in (bars_ours, bars_ref):
        ax.bar_label(bars, fmt="%.1f%%", padding=3, fontsize=10)

    ax.set_xticks(list(x), [name for _, name in MODELS])
    ax.set_ylabel("Problems solved (%)")
    ax.set_ylim(0, 100)
    ax.yaxis.grid(True, color="#e5e5e5")
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.set_title("Pass rate: this benchmark vs SWE-bench Verified", loc="left", fontweight="bold")
    ax.legend(loc="upper right", frameon=False, fontsize=9.5)
    fig.text(0.01, 0.01, "SWE-bench Verified: bash-only leaderboard (mini-SWE-agent) for MiniMax M2.5, M2 and GLM 4.6;\n"
             "gpt-oss-120b: OpenAI's model card, medium reasoning effort. "
             "Sources: eval-sets/swebench_verified.csv.", fontsize=7.5, color="#555555")
    fig.tight_layout(rect=(0, 0.07, 1, 1))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT.with_suffix(".png"), metadata={"Software": None})
    fig.savefig(OUT.with_suffix(".svg"), metadata={"Date": None, "Creator": None})
    print(f"wrote {OUT.with_suffix('.png')} and .svg")
    for m, name in MODELS:
        print(f"  {name:14s} ours {ours[m]:5.1f}%   SWE-bench Verified {ref[m]:5.1f}%")


if __name__ == "__main__":
    main()
