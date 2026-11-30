# Verification record

Local release verification was performed on 2026-11-30 with Python **3.12.2** in the project-local virtual environment. The results below are measured outcomes. Publication and downstream synchronization are recorded separately; successful local tests do not establish those results.

Development versions are pinned in `requirements-dev.txt`: Ruff 0.17.6, pytest 9.2.0, pytest-cov 7.1.0 and coverage.py 7.18.0.

## Required local checks

```sh
python -m ruff check .
python -m ruff format --check .
python -m pytest --cov=task_manager --cov-report=term-missing
python -m build --no-isolation
```

Also install the package in a project-local virtual environment and run the installed `task` executable with isolated synthetic data. Verify a separate process sees the saved state and that deleting a task does not make its ID available for reuse.

## Observed local results

| Check | Result and evidence |
| --- | --- |
| Runtime | Python 3.12.2 in the project-local `.venv` |
| Lint | `python -m ruff check .` — PASS |
| Formatting | `python -m ruff format --check .` — PASS |
| Automated tests | **185 passed**: 40 CLI, 63 model, 41 service and 41 storage tests |
| Statement coverage | **316/318 statements, 99.37%** |
| Branch coverage | **91/92 branches, 98.91%** |
| Combined coverage | **99.27%**, measured by pytest-cov with branch coverage enabled |
| Storage safety | Corrupt/invalid data rejection, failed-write preservation and cleanup tests passed |
| Package build | Source distribution and wheel built successfully |
| Installed product | Wheel installed into a clean `.qa/wheel-env` with `--no-index --no-deps`; console and module entry points ran from outside the source tree |
| Persistence and IDs | Separate installed processes retained data; deleting ID 1 and adding again produced ID 2 |
| Runtime dependencies | Installed package metadata declares none |
| Demonstration | Eight captured installed-command invocations with isolated synthetic data; [exact transcript](demo.txt) |

The uncovered source consists of the two `__main__.py` lines, which run in separate subprocesses rather than the instrumented pytest process, and one defensive parser-dispatch branch. The module entry point was independently exercised through subprocess tests and the clean wheel installation. These results do not imply every possible input or platform has been tested.

## Publication and synchronization

Staged-file privacy review, published commit and matching GitHub Actions results, portfolio deployment and master-index synchronization are pending their respective release steps. Their actual references will be recorded after those steps run. No successful remote publication or deployment is inferred from the local results above.

## Evidence boundaries

The implementation is a single-writer MVP. Tests cannot establish safety for concurrent writers, every filesystem, every operating system or every power-loss event. Source coverage measures executed code, not completeness of behavior.

Personal documentation review, a code walkthrough and the independent priority-filter challenge remain pending. Passing CI alone does not mark this curriculum project Completed.
