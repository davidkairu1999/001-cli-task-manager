# Project 001 report — Command-Line Task Manager

This structured report can be copied into Google Docs and the résumé evidence bank. It records implementation evidence separately from the learner's pending review and independent practice. It is not a claim that a Google Doc has been created or that personal learning is complete.

## Project identity

- Curriculum ID: **001**
- Title: **Command-Line Task Manager**
- Level: **1 — Engineering Foundations**
- Source: [davidkairu1999/001-cli-task-manager](https://github.com/davidkairu1999/001-cli-task-manager)
- Portfolio: [Project 100 dashboard](https://davidkairu1999.github.io/#project100)
- Curriculum: [Master index](https://github.com/davidkairu1999/project100-index)
- Overall implementation and publication result: **PASS**.
- Release status: **Implemented**; application publication, matching CI, live portfolio deployment and index synchronization are verified. **Completed is not claimed**.

## Problem and scope

Build a small installable terminal application that retains tasks across executions. Keep the first implementation understandable through Python's standard library, explicit validation, a modular package and automated tests.

## Verified implementation behavior

The `task` command adds, lists, edits, completes and deletes tasks. Listing supports completion status. Tasks have low, normal or high priority, stable IDs and aware timestamps. A versioned JSON document stores both the records and the next available ID. Corrupt data is rejected, and successful updates use same-directory temporary writes followed by replacement.

No priority-based listing, concurrent-write coordination, remote synchronization, encryption or web service is included.

## Engineering evidence

Local checks on Python 3.12.2 passed **185 tests**: 40 CLI, 63 model, 41 service and 41 storage tests. Measured combined statement and branch coverage was **99.27%** (316/318 statements, 91/92 branches). Ruff linting and formatting checks passed. Source distribution and wheel builds succeeded; a clean environment installed the wheel without runtime dependencies and exercised its console and module entry points from outside the source tree.

The [actual terminal demonstration](demo.txt) contains eight separate installed-command invocations using isolated synthetic tasks. It shows persistence, status and priority handling, edits, completion, deletion and non-reuse of a deleted ID. The [verification record](verification.md) documents scope and remaining coverage boundaries.

The public implementation commit is [`c2b409e8007d6bc0fee3d5f36bb88018dab5aa68`](https://github.com/davidkairu1999/001-cli-task-manager/commit/c2b409e8007d6bc0fee3d5f36bb88018dab5aa68). Its matching [GitHub Actions workflow succeeded](https://github.com/davidkairu1999/001-cli-task-manager/actions/runs/46396244247), including the clean installed-wheel check. Linux CI used Python 3.12.16 and reproduced the 185 passing tests and 99.27% combined coverage. Repository ownership, public visibility, `main` and public README/source accessibility were verified. Review and pattern scanning of 21 staged files found no real credentials, private filesystem paths or real task data.

The exact synthetic transcript was reproduced byte for byte using the final clean wheel installation and fresh data.

## Portfolio and index publication

| Target | Verified release evidence |
| --- | --- |
| Portfolio commit | [`f9427acda60582f5d7f16b81cae02cd59122ebda`](https://github.com/davidkairu1999/davidkairu1999.github.io/commit/f9427acda60582f5d7f16b81cae02cd59122ebda) |
| Portfolio workflow | [Successful validation and deployment](https://github.com/davidkairu1999/davidkairu1999.github.io/actions/runs/46397141290) |
| Live website | [Project 100 dashboard](https://davidkairu1999.github.io/#project100) |
| Master-index commit | [`739fc2fc8e2774384525113bb5e77a598c076ef0`](https://github.com/davidkairu1999/project100-index/commit/739fc2fc8e2774384525113bb5e77a598c076ef0) |

The portfolio passed installation, lint, TypeScript, 73 unit/component tests, production build and 20 end-to-end tests. All 20 browser tests also passed on the live HTTPS site in 6.7 seconds, with zero tested axe violations at 375, 768 and 1440 CSS pixels. Desktop and mobile checks verified the Implemented status, accurate test/coverage details, working source link and sanitized terminal demonstration image. No fake live-demo link was added.

The remote index README matched the local update byte for byte. Within the catalog, the existing Project 001 row was updated; the other 99 records, the 100 IDs, titles and ordering were preserved. Portfolio progress is **1 Implemented, 99 Planned and 0/100 Completed**; the index also retains **0/100 Completed**.

The permanent local workspace lifecycle was updated for explicitly authorized future missions while retaining existing account and workspace safeguards. The report contains no private instruction contents or private filesystem paths. Personal learning evidence remains separate from successful publication.

## Decisions worth discussing

- Separate parsing, task rules, model validation and storage so they can be tested independently.
- Allocate IDs from a persisted counter to prevent reuse after deletion.
- Keep timestamps aware and document their serialized format.
- Reject corrupt data instead of silently treating it as an empty store.
- Use atomic replacement to avoid partial writes while explicitly acknowledging the single-writer limitation.
- Verify a wheel from outside the source tree to test the installed product.

## Learning topics and pending evidence

Topics available for study include `argparse`, dataclasses, type annotations, validation, serialization, filesystem operations, exception boundaries, package entry points, unit/integration testing, coverage and continuous integration.

| Personal milestone | Status |
| --- | --- |
| Documentation review | Pending |
| Personal code walkthrough | Pending |
| Independent priority-filter implementation and tests | Pending |

The learner should record what they personally understood and changed after completing the exercises. No learning-completion flags are inferred from generated code or documentation.

## Draft résumé evidence

Candidate wording for review after the learner's personal walkthrough:

> Implemented a modular Python command-line task manager with validated JSON persistence, stable task IDs and atomic file replacement; verified behavior with 185 automated tests, 99.27% combined statement and branch coverage, and GitHub Actions CI.

The metrics describe the measured implementation and verified CI run. This draft does not claim scale, production usage, performance improvements, completed independent learning or personal mastery.

## Next independent task

Implement a priority filter for `task list`, combine it with the existing status filter, and write focused service and CLI tests. The requirements and acceptance criteria are in the [learning guide](learning-guide.md); the solution remains pending.
