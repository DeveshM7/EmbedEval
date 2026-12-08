# templates/

The blueprints of every instance's container image. When the pipeline turns a pull request
into an instance, it fills these in with that instance's commits, board and tests and writes
the result into the instance's own folder (`apptainer/instances/<project>/<instance>/`), which
is then built into an image.

**Layout:** one folder per project; `<project>/apptainer/` holds what only the Apptainer
images use, and files directly in `<project>/` are shared with, or only for, the older Docker
instances. (The Slurm job templates are a different thing, in `cluster/templates/`.)

Three kinds of file:

- **base images** (`base.def`, `python.def`, `sdk.def`, `nuttx-qemu*.def`): a shared layer with
  the toolchain, built once and reused by many instances;
- **instance recipes** (`instance.def.tmpl`, `Dockerfile.tmpl`): clone the project at the
  commit before the fix, configure and pre-build;
- **test runners** (`run_tests.*`): installed in each image as `run_tests`, which builds, runs
  the instance's tests and reports pass or fail.

| Path | What | Used by |
|---|---|---|
| `zephyr/apptainer/python.def`, `sdk.def` | the Python and SDK base images of each Zephyr era | `scripts/apptainer_util.py` |
| `zephyr/apptainer/instance.def.tmpl` | a Zephyr instance's recipe | `scripts/generate_instance.py` |
| `zephyr/apptainer/run_tests.py` | runs twister for the instance's scenario and reports every test | `scripts/generate_instance.py` |
| `zephyr/lookup/ci_images.json`, `sdk_releases.json` | which Zephyr CI image and SDK release each era needs | `scripts/zephyr_env.py` |
| `riot/apptainer/run_tests.py` | the RIOT test runner (RIOT's images are layers on its upstream CI images) | `scripts/riot_instance.py` |
| `nuttx/apptainer/base.def`, `instance.def.tmpl`, `run_tests.sh.tmpl` | NuttX on the native simulator | `scripts/render_nuttx_instance.py`, `scripts/apptainer_util.py` |
| `nuttx/apptainer/sim_tcbinfo_arm64.patch` | the ARM64 table some 2023 kernels lack, backported so they build | `scripts/apptainer_util.py` |
| `nuttx/qemu-armv8a/nuttx-qemu.def`, `run_tests.sh.tmpl` | NuttX on the arm64 QEMU board: its image and runner (`docs/nuttx_qemu.md`) | `scripts/nuttx_platforms.py` |
| `nuttx/qemu-misc/nuttx-qemu-misc.def` | the image for ARMv7-A and RISC-V QEMU boards | `scripts/nuttx_platforms.py` |
| `nuttx/Dockerfile.tmpl`, `run_tests.sh.tmpl` | the Docker NuttX recipe and runner (the Apptainer ones follow them) | `scripts/render_nuttx_instance.py`, `scripts/nuttx_config.py` |
| `mynewt/apptainer/base.def`, `instance.def.tmpl` | Mynewt's base image and instance recipe | `scripts/render_mynewt_instance.py`, `scripts/apptainer_util.py` |
| `mynewt/run_tests.sh` | the Mynewt test runner, for both runtimes | `scripts/render_mynewt_instance.py`, `scripts/generate_instance.py` |
| `mynewt/Dockerfile.tmpl` | the Docker Mynewt recipe | `scripts/generate_instance.py` |
| `contiki-ng/apptainer/instance.def.tmpl`, `run_tests.py` | a Contiki-NG instance's recipe and runner | `scripts/contiki_ng_pipeline.py` |
