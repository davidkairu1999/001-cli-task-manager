# Learning guide — Command-Line Task Manager

Implementation and publication are separate from personal learning. Your documentation review, code walkthrough and independently implemented change are **pending** until you actually complete them. This guide gives you a route through the code; reading it does not automatically mark the project Completed.

## Read the source in this order

1. `README.md`: run a small isolated example and identify what the user can do.
2. `models.py`: understand one task and the document that contains tasks.
3. `service.py`: follow the operations without worrying about terminal output.
4. `storage.py`: see how Python objects cross the JSON and filesystem boundary.
5. `cli.py`, then `__main__.py`: connect command-line arguments to the service.
6. `pyproject.toml`: find the installed `task` entry point and tool configuration.
7. The matching test files: compare each expected behavior with its implementation.
8. `.github/workflows/ci.yml`: see how the same checks run after publication.

## Important responsibilities

| Function or class | Question it answers |
| --- | --- |
| `Task` | What fields and invariants define a valid task? |
| `TaskState` | What information must survive between executions? |
| `validate_title` | Can this title be stored and displayed safely? |
| `TaskService.add` | Which ID should the next task receive? |
| `TaskService.list_tasks` | Which tasks match the selected completion status? |
| `TaskService.edit` | Which fields may change while identity stays stable? |
| `TaskService.complete` | How is completion recorded without rewriting its history? |
| `TaskService.delete` | How is a task removed without reusing its ID? |
| `JSONStorage.load` | Is the on-disk document valid, missing or corrupt? |
| `JSONStorage.save` | How can a valid new document replace the old one safely? |
| `default_data_path` | Where should data live when no explicit override is given? |

## Trace one command

Use a disposable path for this exercise:

```sh
task --data-file ./.qa/practice.json add "Read the storage module" --priority high
```

The shell passes arguments to the installed `task` entry point. The parser recognizes `add`, the title, the priority and the global data-file option. The CLI creates the storage and service objects. The service validates the title and priority first, then loads the document and constructs a new task with the next available ID and a UTC timestamp. It increments the counter and asks storage to save the new state. Storage validates and serializes the complete document, writes a temporary file, and replaces the destination. The CLI prints confirmation only after the operation succeeds.

Close the terminal and run `list --status all` with the same data-file option. Explain why the task still exists even though no Python process kept it in memory.

## Concepts to explain in your own words

- **Parsing and validation:** a parser checks command structure; domain validation also protects code called outside the CLI and data loaded from a file.
- **Dataclasses:** a concise way to declare related values, without removing the need for validation.
- **Stable identity:** an ID identifies a task even when its title, priority or position changes.
- **Serialization:** datetimes and model instances become JSON-compatible values and are reconstructed when loaded.
- **Separation of concerns:** command output can change without rewriting ID allocation or disk persistence.
- **Atomic replacement:** readers see an old or new complete file, while concurrent read-modify-write conflicts still require separate coordination.
- **Test isolation:** a failing test must not delete or corrupt your real tasks.
- **Exit codes:** scripts need a machine-readable success/failure signal in addition to a helpful message.

## Prediction exercises

Before running each experiment, write the result you expect and why:

1. Add tasks 1 and 2, delete 2, then add another task. Which ID should it receive?
2. Edit the first task's title. Which fields should remain identical?
3. Complete the same task twice. Should its completion timestamp change?
4. List tasks with no status option after completing one task. Which records should appear?
5. Replace a disposable data file with `{broken`. What should the next `add` command do to that file?
6. Save a document with duplicate task IDs or `next_id` lower than an existing ID. Which boundary should reject it?
7. Why is `True` not a valid task ID even though `isinstance(True, int)` is true?

## Debugging exercises

Work only with disposable data and undo your deliberate code changes afterward.

- Read a failed test assertion and identify whether it concerns parsing, task behavior, validation or file persistence before opening the source.
- Temporarily break the ID increment in a practice branch. Find the smallest test that exposes the mistake.
- Simulate `os.replace` failing in a test. Check both the raised error and the original file's bytes.
- Insert a naive timestamp into a copied JSON document. Explain why an explicit offset matters before fixing the copy.
- Install a wheel into a new virtual environment and run it outside the checkout. Diagnose why a missing console-script declaration would differ from a missing package file.

## Interview questions

1. Why is `len(tasks) + 1` an unsafe ID allocator after deletion?
2. What is the difference between a missing data file and invalid stored data?
3. What can go wrong if a program writes directly over the original JSON file?
4. Why must the temporary file be on the same filesystem as its destination?
5. Why does atomic replacement not make two simultaneous writers safe?
6. How does a src-based package layout help reveal packaging mistakes?
7. Which tests would you keep if you replaced JSON with SQLite?
8. What does high coverage tell you, and what does it fail to prove?

## Independent challenge: list by priority

**Status: pending. No completed implementation is supplied.**

Add an optional priority filter to the `list` command. You choose the implementation and write its tests. Keep the existing status filter and persistence format intact.

Acceptance criteria:

- The CLI accepts only `low`, `normal` and `high` as priority filter values.
- Omitting the new option preserves today's listing behavior.
- Priority and status filters combine: a task must match both selected conditions.
- Listing by priority never changes the data file or task IDs.
- Empty matches produce a useful empty-state response rather than an error.
- Invalid priority values produce a clear message and nonzero exit code.
- Unit tests cover each priority, no-filter behavior, combined filters and empty matches.
- CLI tests cover parsing and invalid input. Replace the one existing rejection case for `list --priority high`, because the new feature intentionally makes that command valid, with positive filter tests and invalid-priority-value coverage. Retain all unrelated regression checks.
- Update usage documentation and explain one design choice in your own words.

After finishing, walk through your change without relying on a generated explanation. Record the test command and actual result. Only then can the independent-change evidence be reviewed; documentation review and the personal code walkthrough must also be verified before the curriculum status changes to Completed.
