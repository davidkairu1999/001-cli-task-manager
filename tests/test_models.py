"""Model boundaries protect both command inputs and the stored document."""

from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta, timezone

import pytest

from task_manager.models import (
    MAX_TITLE_LENGTH,
    Task,
    TaskState,
    ValidationError,
    validate_id,
    validate_priority,
    validate_title,
)

CREATED = datetime(2026, 1, 1, 12, 30, tzinfo=UTC)


@pytest.fixture
def task() -> Task:
    return Task(1, "Study Python", False, "normal", CREATED)


def test_title_normalization_and_unicode() -> None:
    assert validate_title("  Study Python  ") == "Study Python"
    assert validate_title("Review café notes ✓") == "Review café notes ✓"
    assert validate_title("x" * MAX_TITLE_LENGTH) == "x" * MAX_TITLE_LENGTH


@pytest.mark.parametrize("title", ["", "   ", "x" * 201, None, 123])
def test_rejects_empty_overlong_or_nontext_titles(title: object) -> None:
    with pytest.raises(ValidationError, match="title"):
        validate_title(title)


@pytest.mark.parametrize(
    "title", ["line\nbreak", "tab\ttext", "escape\x1b[31m", "tail\n"]
)
def test_rejects_terminal_controls_even_at_title_edges(title: str) -> None:
    with pytest.raises(ValidationError, match="control characters"):
        validate_title(title)


@pytest.mark.parametrize("task_id", [0, -1, True, False, 1.0, "1", None])
def test_ids_must_be_positive_real_integers(task_id: object) -> None:
    with pytest.raises(ValidationError, match="positive integer"):
        validate_id(task_id)


def test_large_integer_ids_remain_valid() -> None:
    assert validate_id(10**30) == 10**30


@pytest.mark.parametrize("priority", ["low", "normal", "high"])
def test_supported_priorities(priority: str) -> None:
    assert validate_priority(priority) == priority


@pytest.mark.parametrize("priority", ["urgent", "High", "", None, 1])
def test_rejects_unknown_priorities(priority: object) -> None:
    with pytest.raises(ValidationError, match="Priority"):
        validate_priority(priority)


def test_pending_and_completed_tasks_round_trip(task: Task) -> None:
    assert task.to_dict()["created_at"] == "2026-01-01T12:30:00+00:00"
    assert task.to_dict()["completed_at"] is None
    assert Task.from_dict(task.to_dict()) == task
    completed = replace(
        task, completed=True, completed_at=CREATED + timedelta(minutes=3)
    )
    assert Task.from_dict(completed.to_dict()) == completed


def test_timestamp_offsets_serialize_as_utc(task: Task) -> None:
    offset_task = replace(
        task, created_at=CREATED.astimezone(timezone(timedelta(hours=3)))
    )
    assert offset_task.to_dict()["created_at"] == "2026-01-01T12:30:00+00:00"
    assert Task.from_dict(offset_task.to_dict()) == task


def test_task_records_are_immutable(task: Task) -> None:
    with pytest.raises(FrozenInstanceError):
        task.title = "Unexpected mutation"  # type: ignore[misc]


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"title": " untrimmed "}, "leading or trailing"),
        ({"completed": 1}, "true or false"),
        ({"created_at": CREATED.replace(tzinfo=None)}, "timezone-aware"),
        ({"created_at": "yesterday"}, "timezone-aware"),
        ({"completed": True}, "completion timestamp"),
        ({"completed_at": CREATED}, "completion timestamp"),
        ({"completed": True, "completed_at": "today"}, "timezone-aware"),
        (
            {"completed": True, "completed_at": CREATED - timedelta(seconds=1)},
            "earlier than creation",
        ),
    ],
)
def test_rejects_inconsistent_task_records(
    task: Task, changes: dict, message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        replace(task, **changes)


@pytest.mark.parametrize("timestamp", ["not-a-date", "2026-01-01T12:30:00", None, 42])
def test_rejects_malformed_stored_timestamps(task: Task, timestamp: object) -> None:
    record = task.to_dict()
    record["created_at"] = timestamp
    with pytest.raises(ValidationError, match="created_at"):
        Task.from_dict(record)


@pytest.mark.parametrize(
    "timestamp", ["0001-01-01T00:00:00+01:00", "9999-12-31T23:59:59-01:00"]
)
def test_rejects_stored_timestamps_outside_utc_range(
    task: Task, timestamp: str
) -> None:
    record = task.to_dict()
    record["created_at"] = timestamp
    with pytest.raises(ValidationError, match="supported UTC date range"):
        Task.from_dict(record)


def test_rejects_nonobject_or_changed_task_schema(task: Task) -> None:
    with pytest.raises(ValidationError, match="fields"):
        Task.from_dict([])
    missing = task.to_dict()
    del missing["completed_at"]
    with pytest.raises(ValidationError, match="fields"):
        Task.from_dict(missing)
    extra = task.to_dict() | {"unexpected": True}
    with pytest.raises(ValidationError, match="fields"):
        Task.from_dict(extra)


def test_empty_state_and_preserved_counter_round_trip() -> None:
    assert TaskState().to_dict() == {"version": 1, "next_id": 1, "tasks": []}
    assert TaskState.from_dict({"version": 1, "next_id": 37, "tasks": []}) == TaskState(
        37
    )


def test_state_round_trip_preserves_order_and_gaps(task: Task) -> None:
    state = TaskState(10, [replace(task, id=7), task])
    assert TaskState.from_dict(state.to_dict()) == state


@pytest.mark.parametrize("version", [0, 2, True, "1", None])
def test_rejects_unsupported_or_noninteger_versions(version: object) -> None:
    with pytest.raises(ValidationError, match="version"):
        TaskState.from_dict({"version": version, "next_id": 1, "tasks": []})


@pytest.mark.parametrize(
    "record",
    [
        [],
        None,
        {"next_id": 1, "tasks": []},
        {"version": 1, "next_id": 1, "tasks": [], "extra": True},
        {"version": 1, "next_id": 1, "tasks": {}},
        {"version": 1, "next_id": True, "tasks": []},
        {"version": 1, "next_id": 0, "tasks": []},
    ],
)
def test_rejects_malformed_state_documents(record: object) -> None:
    with pytest.raises(ValidationError):
        TaskState.from_dict(record)


def test_rejects_duplicate_ids_and_nonadvancing_counter(task: Task) -> None:
    with pytest.raises(ValidationError, match="unique"):
        TaskState(2, [task, task])
    with pytest.raises(ValidationError, match="greater"):
        TaskState(1, [task])


@pytest.mark.parametrize("tasks", [{}, ["not-a-task"], [None]])
def test_direct_state_construction_requires_task_records(tasks: object) -> None:
    with pytest.raises(ValidationError, match="valid task records"):
        TaskState(2, tasks)  # type: ignore[arg-type]


def test_serialization_revalidates_mutable_state(task: Task) -> None:
    state = TaskState(2, [task])
    state.next_id = 1
    with pytest.raises(ValidationError, match="greater"):
        state.to_dict()
