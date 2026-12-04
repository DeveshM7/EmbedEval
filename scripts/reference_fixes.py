#!/usr/bin/env python3
"""
Record the size of each evaluated problem's reference fix: the change the project's own
developers merged for it (the "gold patch"), which the agents never see.

    python scripts/reference_fixes.py                       # writes eval-sets/reference_fixes.csv
    python scripts/reference_fixes.py --metadata-ref origin/ports-aligned

For every problem in eval-sets/<project>.txt: the files the fix changed (the instance's
files_changed_by_fix, tests excluded) and the lines it added and removed in those files,
measured as scripts/sample_problems.py does for the Zephyr and RIOT samples (git diff
--numstat from the base commit to the fix commit, limited to the fix's own files).
NuttX: the kernel pull request's change (kernel_base_commit to kernel_merge_commit),
plus any further kernel pull requests the instance needs (extra_fix_prs); the apps
pull request holds the test.

Needs the bare clones on scratch (sample_problems.CLONES). An instance's metadata is read
from apptainer/instances/ when it is in this checkout, otherwise from --metadata-ref (the
branch that holds that project's instances). The output is sorted, so the same inputs
give the same file.
"""

from __future__ import annotations

import argparse
import csv
import getpass
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from sample_problems import CLONES, as_list  # noqa: E402

PROJECTS = ["zephyr", "riot", "nuttx", "mynewt", "contiki-ng"]


def metadata(iid: str, project: str, ref: str) -> dict:
    for p in (ROOT / "apptainer/instances" / iid, ROOT / "apptainer/instances" / project / iid):
        if (p / "metadata.json").exists():
            return json.loads((p / "metadata.json").read_text())
    for rel in (f"apptainer/instances/{project}/{iid}/metadata.json", f"apptainer/instances/{iid}/metadata.json"):
        r = subprocess.run(["git", "-C", str(ROOT), "show", f"{ref}:{rel}"], capture_output=True, text=True)
        if r.returncode == 0:
            return json.loads(r.stdout)
    sys.exit(f"no metadata for {iid} (in this checkout or {ref})")


def numstat(clone: str, a: str, b: str, files: list[str]) -> tuple[int, int]:
    out = subprocess.run(["git", "-C", clone, "diff", "--numstat", a, b, "--", *files],
                         capture_output=True, text=True, check=True).stdout
    add = rem = 0
    for line in out.splitlines():
        x, y, _ = line.split("\t", 2)
        add += int(x) if x.isdigit() else 0
        rem += int(y) if y.isdigit() else 0
    return add, rem


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--metadata-ref", default="origin/ports-aligned")
    ap.add_argument("--out", default=str(ROOT / "eval-sets/reference_fixes.csv"))
    args = ap.parse_args()
    user = getpass.getuser()
    rows = []
    for project in PROJECTS:
        clone = CLONES[project].format(user=user)
        for iid in sorted((ROOT / "eval-sets" / f"{project}.txt").read_text().split()):
            m = metadata(iid, project, args.metadata_ref)
            files = sorted(set(as_list(m.get("files_changed_by_fix"))))
            if project == "nuttx":
                add, rem = numstat(clone, m["kernel_base_commit"], m["kernel_merge_commit"], files)
                for extra in as_list(m.get("extra_fix_prs")):
                    ef = as_list(extra.get("files_changed"))
                    a2, r2 = numstat(clone, extra["base_commit"], extra["head_commit"], ef)
                    add, rem = add + a2, rem + r2
                    files = sorted(set(files) | set(ef))
            else:
                add, rem = numstat(clone, m["base_commit"], m["fix_commit"], files)
            rows.append({"project": project, "instance": iid, "files": len(files),
                         "lines_added": add, "lines_removed": rem, "lines": add + rem})
        print(f"{project}: {sum(r['project'] == project for r in rows)} problems", flush=True)
    with open(args.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {args.out} ({len(rows)} problems)")


if __name__ == "__main__":
    main()
