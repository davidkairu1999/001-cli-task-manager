"""Business-rule tests use an in-memory store; filesystem tests are separate."""

from copy import deepcopy
from datetime import UTC, timedelta

import pytest

from task_manager.models import TaskState, ValidationError
from task_manager.service import TaskNotFoundError, TaskService


class MemoryStore:
    def __init__(self) -> None:
        self.state = TaskState()
        self.loads = 0
        self.saves = 0
        self.fail_writes = False

    def load(self) -> TaskState:
        self.loads += 1
        return deepcopy(self.state)

    def save(self, state: TaskState) -> None:
        if self.fail_writes:
            raise OSError("Synthetic write failure")
        self.state = deepcopy(state)
        self.saves += 1


@pytest.fixture
def store() -> MemoryStore:
    return MemoryStore()


@pytest.fixture
def service(store: MemoryStore) -> TaskService:
    return TaskService(store)


def test_add_normalizes_title_and_uses_pending_normal_defaults(
    service: TaskService,
) -> None:
    task = service.add("  Study Python  ")
    assert (task.id, task.title, task.completed, task.priority) == (
        1,
        "Study Python",
        False,
        "normal",
    )
    assert task.created_at.tzinfo is UTC
    assert task.completed_at is None
    assert service.list_tasks() == [task]


def test_add_priorities_and_list_preserve_creation_order(service: TaskService) -> None:
    first = service.add("Low priority", "low")
    second = service.add("High priority", "high")
    assert service.list_tasks("all") == [first, second]
    assert [task.id for task in service.list_tasks()] == [1, 2]


def test_empty_lists_for_every_supported_status(service: TaskService) -> None:
    for status in ("pending", "completed", "all"):
        assert service.list_tasks(status) == []


def test_status_filters_and_default_pending(service: TaskService) -> None:
    pending = service.add("Still pending")
    original = service.add("Finish this")
    completed = service.complete(original.id)
    assert service.list_tasks() == [pending]
    assert service.list_tasks("pending") == [pending]
    assert service.list_tasks("completed") == [completed]
    assert service.list_tasks("all") == [pending, completed]


@pytest.mark.parametrize("status", ["done", "low", "", None])
def test_unknown_statuses_are_rejected_without_reading(
    service: TaskService, store: MemoryStore, status: str
) -> None:
    with pytest.raises(ValidationError, match="Status"):
        service.list_tasks(status)
    assert store.loads == 0


def test_complete_sets_aware_timestamp_and_preserves_identity(
    service: TaskService,
) -> None:
    original = service.add("Complete this", "high")
    completed = service.complete(original.id)
    assert completed.completed is True
    assert completed.completed_at is not None
    assert completed.completed_at.utcoffset() == timedelta(0)
    assert completed.completed_at >= completed.created_at
    assert (
        completed.id,
        completed.title,
        completed.priority,
        completed.created_at,
    ) == (
        original.id,
        original.title,
        original.priority,
        original.created_at,
    )


def test_completing_twice_is_idempotent_without_rewriting(
    service: TaskService, store: MemoryStore
) -> None:
    task = service.add("Finish once")
    completed = service.complete(task.id)
    saves = store.saves
    assert service.complete(task.id) == completed
    assert store.saves == saves


def test_edit_title_priority_or_both(service: TaskService) -> None:
    task = service.add("Original", "low")
    renamed = service.edit(task.id, "  Renamed  ")
    assert renamed.title == "Renamed"
    assert renamed.priority == "low"
    reprioritized = service.edit(task.id, priority="high")
    assert reprioritized.title == "Renamed"
    assert reprioritized.priority == "high"
    both = service.edit(task.id, "Final title", "normal")
    assert both.title == "Final title"
    assert both.priority == "normal"
    assert both.id == task.id
    assert both.created_at == task.created_at


def test_edit_completed_task_keeps_completion_evidence(service: TaskService) -> None:
    original = service.add("Original")
    completed = service.complete(original.id)
    edited = service.edit(original.id, "Better title")
    assert edited.completed
    assert edited.completed_at == completed.completed_at
    assert edited.created_at == original.created_at


def test_delete_only_removes_requested_task(service: TaskService) -> None:
    first = service.add("First")
    second = service.add("Second")
    assert service.delete(first.id) == first
    assert service.list_tasks("all") == [second]


def test_ids_never_reuse_after_deletion_or_service_restart(
    service: TaskService, store: MemoryStore
) -> None:
    first = service.add("First")
    second = service.add("Second")
    service.delete(second.id)
    restarted = TaskService(store)
    third = restarted.add("Third")
    assert third.id == 3
    restarted.delete(first.id)
    restarted.delete(third.id)
    assert restarted.list_tasks("all") == []
    assert TaskService(store).add("Fourth").id == 4


@pytest.mark.parametrize("command", ["complete", "delete", "edit"])
def test_missing_task_is_an_error_without_writing(
    service: TaskService, store: MemoryStore, command: str
) -> None:
    with pytest.raises(TaskNotFoundError, match="Task 42 was not found"):
        if command == "edit":
            service.edit(42, "New title")
        else:
            getattr(service, command)(42)
    assert store.saves == 0


@pytest.mark.parametrize("task_id", [0, -1, True, "1"])
@pytest.mark.parametrize("command", ["complete", "delete", "edit"])
def test_invalid_ids_are_rejected_before_loading(
    service: TaskService, store: MemoryStore, task_id: object, command: str
) -> None:
    with pytest.raises(ValidationError, match="positive integer"):
        if command == "edit":
            service.edit(task_id, "New title")  # type: ignore[arg-type]
        else:
            getattr(service, command)(task_id)
    assert store.loads == 0
    assert store.saves == 0


@pytest.mark.parametrize("title", ["", " ", "bad\ntext"])
def test_invalid_add_title_never_reads_or_saves(
    service: TaskService, store: MemoryStore, title: str
) -> None:
    with pytest.raises(ValidationError):
        service.add(title)
    assert store.loads == store.saves == 0


def test_invalid_priority_never_reads_or_saves(
    service: TaskService, store: MemoryStore
) -> None:
    with pytest.raises(ValidationError, match="Priority"):
        service.add("Valid title", "urgent")
    assert store.loads == store.saves == 0


@pytest.mark.parametrize("changes", [{}, {"title": ""}, {"priority": "urgent"}])
def test_invalid_edits_leave_existing_state_unchanged(
    service: TaskService, store: MemoryStore, changes: dict
) -> None:
    original = service.add("Keep this", "high")
    saves = store.saves
    with pytest.raises(ValidationError):
        service.edit(original.id, **changes)
    assert store.state.tasks == [original]
    assert store.saves == saves


@pytest.mark.parametrize("command", ["add", "edit", "complete", "delete"])
def test_write_failures_do_not_mutate_loaded_state(
    service: TaskService,
    store: MemoryStore,
    command: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task = service.add("Original")
    before = deepcopy(store.state)
    # Return the original object to expose accidental in-place service mutations.
    monkeypatch.setattr(store, "load", lambda: store.state)
    store.fail_writes = True
    with pytest.raises(OSError, match="Synthetic write failure"):
        if command == "add":
            service.add("Another")
        elif command == "edit":
            service.edit(task.id, "Edited")
        else:
            getattr(service, command)(task.id)
    assert store.state == before


def test_separate_service_objects_reload_shared_state(store: MemoryStore) -> None:
    first_service = TaskService(store)
    second_service = TaskService(store)
    first = first_service.add("First")
    second = second_service.add("Second")
    assert first_service.list_tasks("all") == [first, second]
    assert store.loads == 3
