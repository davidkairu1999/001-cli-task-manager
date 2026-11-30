# Project 001 — Command-Line Task Manager

A small Python application for managing persistent tasks from the terminal. This foundational Project 100 implementation keeps command parsing, task rules and file persistence separate so each part can be understood and tested.

[Source repository](https://github.com/davidkairu1999/001-cli-task-manager) · [Portfolio](https://davidkairu1999.github.io/#project100) · [Project 100 index](https://github.com/davidkairu1999/project100-index)

## Features

- Add, list, edit, complete and delete tasks with the installed `task` command.
- List pending, completed or all tasks; pending is the default.
- Set low, normal or high priority when adding or editing; normal is the default.
- Keep stable integer IDs across restarts and deletions. Deleted IDs are not reused.
- Store timezone-aware creation and optional completion timestamps.
- Validate input and reject corrupt or unsupported stored data without replacing it.
- Write a complete JSON update to a same-directory temporary file before atomic replacement.
- Run entirely on the Python standard library; development tools are separate dependencies.

Project status: **Implemented**. The public release and its matching [GitHub Actions run](https://github.com/davidkairu1999/001-cli-task-manager/actions/runs/46396244247) are verified. The [live portfolio](https://davidkairu1999.github.io/#project100) and [master index](https://github.com/davidkairu1999/project100-index) show Project 001 as Implemented; curriculum completion remains **0/100**. Priority-based listing is reserved for the independent learning exercise. Personal review and practice remain pending, so **Completed** is not claimed. See the [verification record](docs/verification.md) for measured results and synchronization evidence.

## Install

Use Python 3.12 and a project-local virtual environment:

```sh
git clone https://github.com/davidkairu1999/001-cli-task-manager.git
cd 001-cli-task-manager
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install .
task --help
```

On Windows, activate the environment with `.venv\Scripts\Activate.ps1` in PowerShell. The environment makes the installed `task` command available without changing global Python packages. `python -m task_manager` is an equivalent entry point.

## Use

```sh
task add "Study Python"
task add "Build Project 001" --priority high
task list
task list --status completed
task list --status all
task edit 1 "Study Python and Git"
task edit 1 --priority low
task complete 2
task delete 2
```

Titles are trimmed and must contain 1–200 printable characters. Empty titles and control characters are rejected. IDs must be positive integers. Completing an already completed task is safe and retains its original completion time.

| Exit code | Meaning |
| --- | --- |
| `0` | Command succeeded, including a valid empty list or help output |
| `1` | Task not found, invalid stored data, or a filesystem/operational failure |
| `2` | Invalid command syntax, argument, title or priority |

### Choose a data file

The global option must appear before the subcommand:

```sh
task --data-file ./.qa/tasks.json add "Isolated practice task"
task --data-file ./.qa/tasks.json list --status all
```

Alternatively, set `TASK_MANAGER_DATA_FILE` to a file path. The explicit `--data-file` option takes precedence. Keep real task files outside the repository.

Without an override, storage uses the first applicable location:

| Environment | Data file |
| --- | --- |
| Absolute `XDG_DATA_HOME` is set | `$XDG_DATA_HOME/project100-task-manager/tasks.json` |
| macOS | `~/Library/Application Support/project100-task-manager/tasks.json` |
| Windows | `%LOCALAPPDATA%/project100-task-manager/tasks.json`; falls back to `~/AppData/Local/…` |
| Linux and other systems | `~/.local/share/project100-task-manager/tasks.json` |

Relative `XDG_DATA_HOME` or `LOCALAPPDATA` values are ignored. A missing file starts an empty task list; a corrupt file is an error. Do not delete a damaged file until you have saved a copy and decided how to recover it.

### Actual terminal demonstration

Captured from eight separate invocations of the installed `task` executable using only synthetic tasks. `TASK_MANAGER_DATA_FILE` pointed to an isolated file under `.qa/demo/`; no real personal data was used. The deleted ID `2` is not reused: the next task receives ID `3`. The plain-text record is [docs/demo.txt](docs/demo.txt).

```text
$ task add 'Study Python'
Added task 1: Study Python [normal]
$ task add 'Build Project 001' --priority high
Added task 2: Build Project 001 [high]
$ task complete 2
Completed task 2: Build Project 001
$ task edit 1 'Study Python and Git' --priority low
Updated task 1: Study Python and Git [low]
$ task list --status all
ID  STATUS     PRIORITY  TITLE
1   pending    low       Study Python and Git
2   completed  high      Build Project 001
$ task delete 2
Deleted task 2: Build Project 001
$ task add 'Write project notes'
Added task 3: Write project notes [normal]
$ task list --status all
ID  STATUS     PRIORITY  TITLE
1   pending    low       Study Python and Git
3   pending    normal    Write project notes
```

## Data and architecture

The JSON document contains a schema version, a `next_id` counter and task records. IDs are allocated from the counter rather than the number of remaining tasks. Timestamps use ISO 8601 with an explicit UTC offset, for example `2026-11-30T14:00:00+00:00`; this example explains the format and is not an execution timestamp.

```text
terminal → cli.py → service.py → storage.py → JSON file
                     ↕              ↕
                   models.py validates task and document invariants
```

The `src/` layout separates installable application code from tests and documentation. See [Architecture](docs/architecture.md) for design decisions and [Learning guide](docs/learning-guide.md) for a source walkthrough.

## Develop and verify

Inside the activated virtual environment:

```sh
python -m pip install -r requirements-dev.txt
python -m pip install --no-build-isolation --no-deps -e .
python -m ruff check .
python -m ruff format --check .
python -m pytest --cov=task_manager --cov-report=term-missing
```

Development tools are pinned in `requirements-dev.txt`. Tests isolate data in temporary directories and cover validation, task operations, persistence, command behavior, invalid files and failed atomic writes. [Verification](docs/verification.md) records actual results rather than a target coverage claim.

The recorded local release check on Python 3.12.2 passed **185 tests**, Ruff linting and Ruff formatting. Measured coverage was **99.27% combined statement and branch coverage**: 316/318 statements and 91/92 branches. Source distribution and wheel builds passed, and the wheel's installed console command and module entry point were exercised outside the source tree.

GitHub Actions repeated the application checks successfully on Linux with Python 3.12.16, again passing 185 tests with 99.27% combined coverage. The separate portfolio deployment passed its quality workflow and all 20 browser tests against the live HTTPS site. Exact commits and workflow links are preserved in the verification record.

GitHub Actions repeats formatting, linting and tests on Python 3.12. It also builds a wheel, installs it into a fresh environment, and exercises the console command from outside the source directory.

## Decisions and limits

JSON makes the first storage format easy to inspect and test. A separate counter prevents ID reuse. Atomic replacement reduces the risk of a partially written file, and validation prevents silently accepting inconsistent state.

- Run one writer at a time. Atomic replacement does **not** prevent lost updates from concurrent processes.
- This is a local, plaintext task store, without encryption, synchronization or backups.
- Large collections are read and rewritten as a whole; there is no database or indexed search.
- There is no undo, recurring schedule, priority listing filter or automatic schema migration.
- A successful file replacement is not a full cross-platform guarantee against every power-loss scenario.

Possible later extensions include backup/export commands, search, an explicit migration path and a transactional storage backend when requirements justify one. The next independent task is the priority filter in the learning guide; its solution is deliberately not included.
