# Architecture and engineering decisions

The application has four main responsibilities: interpret a command, apply task rules, validate data, and persist a new state. These responsibilities are separate so failures can be understood and tested without starting an interactive terminal or touching real task data.

## Command parsing

`cli.py` uses `argparse` subcommands for `add`, `list`, `edit`, `complete` and `delete`. The parser handles required arguments, supported choices and help text. A global `--data-file` option selects an isolated store; the CLI also supports the `TASK_MANAGER_DATA_FILE` environment variable.

The CLI passes meaningful values to the service and renders the result. Business rules do not depend on terminal formatting. The installed `task` script is declared in `pyproject.toml`; `__main__.py` exposes the same behavior through `python -m task_manager`.

## Data models

`models.py` defines dataclasses for a task and the complete stored state. A task has an ID, title, completion flag, priority, creation timestamp and optional completion timestamp. A document has schema version `1`, `next_id`, and a list of tasks.

Validation checks types and relationships, including positive integer IDs, unique IDs, valid priorities, aware timestamps and consistent completion state. The next ID must be greater than every existing ID. Booleans are not accepted as integers just because Python makes `bool` a subclass of `int`.

Task timestamps are timezone-aware `datetime` objects in memory. JSON uses ISO 8601 text with an explicit offset. Commands create timestamps in UTC, which avoids ambiguity when the machine changes time zones.

## Business logic

`service.py` implements `TaskService`. Its methods reload state, apply one operation and save only when an update is required. Task IDs come from `next_id`; deleting a task never decreases that counter. Editing preserves the ID and creation time. Repeating `complete` preserves the original completion timestamp.

Listing filters by completion status while preserving stored order. Priority can be changed on a task, but listing by priority has not been implemented. That extension is reserved for the learner.

The service accepts a storage object through a small interface. Tests can use a simple in-memory store to focus on business behavior; storage tests separately exercise real temporary files.

## Persistent storage

`storage.py` handles paths, JSON decoding, schema validation and writes. A missing file represents a legitimate empty state. Invalid JSON, invalid UTF-8, duplicate object keys, invalid task records or unsupported versions produce a `StorageError` instead of being treated as an empty list.

Before updating an existing store, its current contents are checked. A valid replacement is serialized completely, then written to a temporary file in the destination directory. The writer flushes Python's buffer, calls `os.fsync` on the temporary file, closes it and uses `os.replace` to replace the destination. Creating the temporary file in the same directory keeps the replacement on the same filesystem.

If writing or replacement fails, the prior file is retained where replacement has not occurred. Temporary files are cleaned up where possible. A cleanup failure cannot justify hiding the original storage failure. The implementation does not promise recovery from every disk, network filesystem or power-loss condition.

Atomic replacement protects against exposing an incomplete JSON write. It does not provide a transaction across two separate processes: both can read the same old state and then replace each other's updates. This MVP supports one writer at a time and has no locking protocol.

## Error boundaries

Model and service validation errors explain invalid input or missing tasks. Storage errors explain invalid data and filesystem failures without displaying the private contents of a task file. The CLI turns expected application errors into a concise message and a nonzero exit status. Programming errors remain test failures rather than being silently treated as success.

## Why JSON instead of SQLite?

The foundational goal is to make serialization, validation and file replacement visible. JSON is sufficient for a small single-user collection and needs no schema engine or runtime dependency. Its costs are whole-file reads and writes, no concurrent update coordination, and no indexed queries.

SQLite would become appropriate for larger data, richer queries or transactional updates. Avoiding it here keeps the learning scope focused; it is not a claim that JSON is the better storage choice for every task manager.

## Packaging and continuous integration

The `src/` package layout helps distinguish installed code from files in the working directory. CI checks a normal installation, runs Ruff and pytest, builds a wheel, and installs that wheel into a fresh environment before testing from an unrelated temporary working directory. This catches a console script or package that works only because the source tree is on Python's import path.

The workflow grants read-only repository access, disables persisted checkout credentials and pins maintained official actions to specific commits. It runs on `main` pushes, pull requests targeting `main`, and manual dispatches. It does not publish to PyPI.

References: [GitHub's Python CI guide](https://docs.github.com/en/actions/tutorials/build-and-test-code/python), [setup-python](https://github.com/actions/setup-python), and [checkout](https://github.com/actions/checkout).
