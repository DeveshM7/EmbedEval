#!/usr/bin/env python3
"""
Compile the full evaluation's results into the report's tables and charts.

    python scripts/compile_results.py            # writes results/summary.csv, results/report.md,
                                                 # results/charts/*.svg
    python scripts/compile_results.py --check    # fail if any of those would change

Reads only committed files, so the same commit always gives the same output, byte for byte:

    results/<profile>/<project>/<problem>/   grade.json and run.json of every run
    eval-sets/<project>.txt                   the problems of each project
    eval-sets/reference_fixes.csv             each problem's reference-fix size
                                              (scripts/reference_fixes.py)
    eval-sets/swebench_verified.csv           each model's SWE-bench Verified score, with its source

and writes four sections: the dataset's composition, the pass rates (with the SWE-bench
Verified comparison), the pass rates by the reference fix's size, and the steps and time
the models took. Every listed problem must have a grade for every model, or it stops.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
SETS = ROOT / "eval-sets"

MODELS = [("minimax-m25-nvfp4-thinkfix", "MiniMax M2.5"), ("minimax-m2", "MiniMax M2"),
          ("glm-46-nvfp4", "GLM 4.6"), ("gpt-oss-120b", "gpt-oss-120b")]
PROJECTS = [("zephyr", "Zephyr"), ("riot", "RIOT"), ("nuttx", "NuttX"),
            ("mynewt", "Apache Mynewt"), ("contiki-ng", "Contiki-NG")]
# Trajectories whose one ~25 GB command output was cut before publishing (results/README.md).
TRIMMED = {("minimax-m2", "riot__riot-17342"), ("minimax-m25-nvfp4-thinkfix", "riot__riot-20720"),
           ("glm-46-nvfp4", "riot__riot-20676")}
SUMMARY_COLS = ["model", "project", "instance", "grade", "exit_status", "steps", "minutes",
                "hit_time_cap", "hit_step_limit", "error", "think_repairs", "tool_arg_repairs",
                "trajectory_trimmed"]
FILE_BUCKETS = ["1", "2-3", "4+"]
SIZE_BUCKETS = ["small", "medium", "large"]


# -- inputs -----------------------------------------------------------------------------

def load_runs() -> list[dict]:
    runs = []
    for prof, _ in MODELS:
        for proj, _ in PROJECTS:
            want = sorted((SETS / f"{proj}.txt").read_text().split())
            found = {}
            d = RESULTS / prof / proj
            for g in sorted(d.glob("*/grade.json")) if d.exists() else []:
                grade = json.loads(g.read_text())
                rp = g.parent / "run.json"
                run = json.loads(rp.read_text()) if rp.exists() else {}
                found[grade["instance_id"]] = (grade, run)
            missing = [i for i in want if i not in found]
            extra = [i for i in found if i not in want]
            if missing or extra:
                sys.exit(f"{prof}/{proj}: missing {missing}, not in eval-sets/{proj}.txt {extra}")
            for iid in want:
                grade, run = found[iid]
                runs.append({
                    "model": prof, "project": proj, "instance": iid,
                    "grade": grade.get("grade"),
                    "exit_status": run.get("exit_status", grade.get("exit_status")),
                    "steps": run.get("steps"),
                    "minutes": round((run.get("elapsed_seconds") or 0) / 60, 1),
                    "hit_time_cap": run.get("hit_time_cap"),
                    "hit_step_limit": run.get("hit_step_limit"),
                    "error": grade.get("error"),
                    "think_repairs": run.get("think_repairs"),
                    "tool_arg_repairs": run.get("tool_arg_repairs"),
                    "trajectory_trimmed": (prof, iid) in TRIMMED})
    return runs


def load_fixes() -> dict[str, dict]:
    rows = list(csv.DictReader(open(SETS / "reference_fixes.csv")))
    fixes = {r["instance"]: {"project": r["project"], "files": int(r["files"]),
                             "lines": int(r["lines"])} for r in rows}
    v = sorted(f["lines"] for f in fixes.values())             # terciles over all problems,
    lo, hi = v[len(v) // 3], v[2 * len(v) // 3]                # as scripts/sample_problems.py
    for f in fixes.values():
        f["size"] = "small" if f["lines"] <= lo else "medium" if f["lines"] <= hi else "large"
        f["files_bucket"] = "1" if f["files"] == 1 else "2-3" if f["files"] <= 3 else "4+"
    fixes["_cuts"] = {"lo": lo, "hi": hi}
    return fixes


def load_reference() -> dict[str, dict]:
    return {r["profile"]: r for r in csv.DictReader(open(SETS / "swebench_verified.csv"))}


# -- helpers ----------------------------------------------------------------------------

def pct(k: int, n: int) -> str:
    return f"{100 * k / n:.1f}%" if n else "-"


def rate(k: int, n: int) -> str:
    return f"{k}/{n} ({pct(k, n)})"


def med(xs: list, decimals: bool = False) -> str:
    xs = [x for x in xs if x is not None]
    if not xs:
        return "-"
    m = statistics.median(xs)
    return f"{m:.1f}" if decimals or not float(m).is_integer() else f"{m:.0f}"


def table(head: list[str], rows: list[list], right_from: int = 1, right_to: int | None = None) -> str:
    right_to = len(head) if right_to is None else right_to
    align = ["---:" if right_from <= i < right_to else "---" for i in range(len(head))]
    out = ["| " + " | ".join(head) + " |", "|" + "|".join(align) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


# -- SVG charts (written by hand: no plotting library, and byte-identical every run) ----

def bar_chart(title: str, groups: list[str], series: list[tuple[str, str, list[float]]],
              ymax: float, unit: str, width: int = 760) -> str:
    """Grouped vertical bars. series: (label, colour, one value per group)."""
    H, top, bottom, left, right = 380, 48, 64, 52, 16
    ph, pw = H - top - bottom, width - left - right
    gw = pw / len(groups)
    bw = min(44, gw * 0.8 / len(series))
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{H}" '
         f'viewBox="0 0 {width} {H}" font-family="Helvetica, Arial, sans-serif" font-size="12">',
         f'<rect width="{width}" height="{H}" fill="#ffffff"/>',
         f'<text x="{left}" y="22" font-size="15" font-weight="bold" fill="#1a1a1a">{title}</text>']
    for t in range(0, int(ymax) + 1, int(ymax) // 5 or 1):
        y = top + ph - ph * t / ymax
        s.append(f'<line x1="{left}" x2="{width - right}" y1="{y:.1f}" y2="{y:.1f}" stroke="#e3e3e3"/>')
        s.append(f'<text x="{left - 6}" y="{y + 4:.1f}" text-anchor="end" fill="#555">{t}{unit}</text>')
    for gi, g in enumerate(groups):
        x0 = left + gi * gw + (gw - bw * len(series)) / 2
        for si, (_, colour, vals) in enumerate(series):
            v = vals[gi]
            h = ph * v / ymax
            x = x0 + si * bw
            s.append(f'<rect x="{x:.1f}" y="{top + ph - h:.1f}" width="{bw - 3:.1f}" height="{h:.1f}" fill="{colour}"/>')
            s.append(f'<text x="{x + (bw - 3) / 2:.1f}" y="{top + ph - h - 4:.1f}" text-anchor="middle" '
                     f'font-size="11" fill="#1a1a1a">{v:.1f}</text>' if unit == "%" else
                     f'<text x="{x + (bw - 3) / 2:.1f}" y="{top + ph - h - 4:.1f}" text-anchor="middle" '
                     f'font-size="11" fill="#1a1a1a">{v:g}</text>')
        s.append(f'<text x="{left + gi * gw + gw / 2:.1f}" y="{top + ph + 18}" text-anchor="middle" '
                 f'fill="#1a1a1a">{g}</text>')
    lx = left
    for label, colour, _ in series:
        s.append(f'<rect x="{lx}" y="{H - 22}" width="12" height="12" fill="{colour}"/>')
        s.append(f'<text x="{lx + 17}" y="{H - 12}" fill="#1a1a1a">{label}</text>')
        lx += 24 + 7 * len(label)
    s.append(f'<line x1="{left}" x2="{width - right}" y1="{top + ph}" y2="{top + ph}" stroke="#888"/>')
    s.append("</svg>")
    return "\n".join(s) + "\n"


# -- the report -------------------------------------------------------------------------

def compile_all() -> dict[str, str]:
    runs = load_runs()
    fixes = load_fixes()
    cuts = fixes.pop("_cuts")
    ref = load_reference()
    names = dict(MODELS)
    pnames = dict(PROJECTS)
    out: dict[str, str] = {}

    # summary.csv
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=SUMMARY_COLS, lineterminator="\n")
    w.writeheader()
    for r in runs:
        w.writerow({k: ("" if r[k] is None else r[k]) for k in SUMMARY_COLS})
    out["summary.csv"] = buf.getvalue()

    passed = lambda rs: sum(r["grade"] == "pass" for r in rs)  # noqa: E731
    sel = lambda **kw: [r for r in runs if all(r[k] == v for k, v in kw.items())]  # noqa: E731
    n_all = len(fixes)
    md = ["# Full evaluation: results", "",
          "Generated by `scripts/compile_results.py` from the committed run records; do not edit by hand.",
          f"Four models, {n_all} problems from five embedded C projects, one run per model and problem "
          f"({len(runs)} runs). Setup and the changes made to the raw outputs: `results/README.md`.", ""]

    # 1. composition
    md += ["## 1. The dataset", "",
           "Size of each problem's reference fix (the change the project's developers merged, which the "
           "agent never sees): files changed and lines added plus removed, tests excluded. "
           f"Size groups are thirds of all {n_all} problems: small up to {cuts['lo']} lines, medium up to "
           f"{cuts['hi']}, large above.", ""]
    rows = []
    for proj, pn in PROJECTS + [("_all", "All")]:
        fs = [f for f in fixes.values() if proj == "_all" or f["project"] == proj]
        lines = sorted(f["lines"] for f in fs)
        q = statistics.quantiles(lines, n=4, method="inclusive")
        rows.append([f"**{pn}**" if proj == "_all" else pn, len(fs),
                     f"{med(lines)} ({q[0]:g}-{q[2]:g})", med([f["files"] for f in fs])]
                    + [sum(f["size"] == b for f in fs) for b in SIZE_BUCKETS]
                    + [sum(f["files_bucket"] == b for f in fs) for b in FILE_BUCKETS])
    md += [table(["Project", "Problems", "Median lines (middle half)", "Median files",
                  "Small", "Medium", "Large", "1 file", "2-3 files", "4+ files"], rows), ""]

    # 2. pass rates
    md += ["## 2. Pass rates", "",
           "A run passes when its patch applies, builds, and passes the hidden tests.", ""]
    rows = []
    for prof, mn in MODELS:
        rows.append([mn] + [rate(passed(sel(model=prof, project=p)), len(sel(model=prof, project=p)))
                            for p, _ in PROJECTS]
                    + [f"**{rate(passed(sel(model=prof)), len(sel(model=prof)))}**"])
    md += [table(["Model"] + [pn for _, pn in PROJECTS] + ["All"], rows), ""]
    md += ["### Against SWE-bench Verified", "", "![Pass rates](charts/pass_rates.svg)", ""]
    rows, ours, theirs = [], [], []
    for prof, mn in MODELS:
        k, n = passed(sel(model=prof)), len(sel(model=prof))
        o, t = 100 * k / n, float(ref[prof]["score"])
        ours.append(round(o, 1)); theirs.append(t)
        rows.append([mn, f"{o:.1f}%", f"{t:.1f}%", f"{o - t:+.1f}", ref[prof]["setting"], ref[prof]["source"]])
    md += [table(["Model", f"Ours ({n_all} problems)", "SWE-bench Verified", "Difference", "Their setting",
                  "Source"], rows, right_to=4), ""]
    out["charts/pass_rates.svg"] = bar_chart(
        "Pass rate: embedded C (this benchmark) vs SWE-bench Verified", [mn for _, mn in MODELS],
        [(f"This benchmark ({n_all} problems)", "#2a6fb0", ours), ("SWE-bench Verified", "#b5b5b5", theirs)],
        100, "%")

    # 3. by difficulty
    md += ["## 3. Pass rates by the reference fix's size", "", "![By size](charts/pass_by_size.svg)", ""]
    for key, buckets, label in (("size", SIZE_BUCKETS, "Lines changed"),
                                ("files_bucket", FILE_BUCKETS, "Files changed")):
        head = ["Model"] + [f"{b} ({sum(f[key] == b for f in fixes.values())})" for b in buckets]
        rows = []
        for prof, mn in MODELS:
            rs = sel(model=prof)
            rows.append([mn] + [rate(passed([r for r in rs if fixes[r["instance"]][key] == b]),
                                     sum(fixes[r["instance"]][key] == b for r in rs)) for b in buckets])
        md += [f"**{label}** (problems in each group in brackets)", "", table(head, rows), ""]
    out["charts/pass_by_size.svg"] = bar_chart(
        "Pass rate by the reference fix's size (lines changed)", [mn for _, mn in MODELS],
        [(b, c, [round(100 * passed([r for r in sel(model=p) if fixes[r["instance"]]["size"] == b])
                       / max(1, sum(fixes[r["instance"]]["size"] == b for r in sel(model=p))), 1)
                 for p, _ in MODELS])
         for b, c in zip(SIZE_BUCKETS, ("#8cc0e8", "#2a6fb0", "#123f6b"))], 100, "%")

    # 4. steps and time
    md += ["## 4. Steps and time", "",
           "Medians per run. Steps (one model reply and its command each; limit 250) do not depend on the "
           "hardware. Minutes do: the models ran on different numbers of nodes, with two or three agents "
           "sharing each model server, and runs stop at the 2-hour limit.", "",
           "![Steps](charts/steps.svg)", ""]
    rows = []
    for prof, mn in MODELS:
        rs = sel(model=prof)
        ps, fs = [r for r in rs if r["grade"] == "pass"], [r for r in rs if r["grade"] != "pass"]
        rows.append([mn, med([r["steps"] for r in rs]), med([r["steps"] for r in ps]),
                     med([r["steps"] for r in fs]), med([r["minutes"] for r in rs], True),
                     med([r["minutes"] for r in ps], True), med([r["minutes"] for r in fs], True),
                     sum(bool(r["hit_time_cap"]) for r in rs), sum(bool(r["hit_step_limit"]) for r in rs)])
    md += [table(["Model", "Steps, all", "Steps, passes", "Steps, fails", "Minutes, all", "Minutes, passes",
                  "Minutes, fails", "Hit 2 h limit", "Hit step limit"], rows), ""]
    rows = []
    for prof, mn in MODELS:
        rows.append([mn] + [med([r["steps"] for r in sel(model=prof, project=p)]) for p, _ in PROJECTS])
    md += ["**Median steps per project**", "", table(["Model"] + [pn for _, pn in PROJECTS], rows), ""]
    out["charts/steps.svg"] = bar_chart(
        "Median steps per run", [mn for _, mn in MODELS],
        [(lab, c, [float(med([r["steps"] for r in sel(model=p) if f(r)])) for p, _ in MODELS])
         for lab, c, f in (("Passed", "#2a6fb0", lambda r: r["grade"] == "pass"),
                           ("Failed", "#c8553d", lambda r: r["grade"] != "pass"))],
        250, "")
    out["report.md"] = "\n".join(md)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="only check that the outputs are up to date")
    args = ap.parse_args()
    files = compile_all()
    stale = [p for p, text in files.items()
             if not (RESULTS / p).exists() or (RESULTS / p).read_text() != text]
    if args.check:
        print("up to date" if not stale else f"out of date: {', '.join(stale)}")
        sys.exit(1 if stale else 0)
    for p, text in files.items():
        (RESULTS / p).parent.mkdir(parents=True, exist_ok=True)
        (RESULTS / p).write_text(text)
    print(f"wrote {', '.join(sorted(files))} in results/ ({len(stale)} changed)")


if __name__ == "__main__":
    main()
