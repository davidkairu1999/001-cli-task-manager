"""Task operations, separate from argument parsing and JSON file handling."""

from dataclasses import replace
from datetime import UTC, datetime
from typing import Protocol

from task_manager.models import (
    STATUSES,
    Task,
    TaskState,
    ValidationError,
    validate_id,
    validate_priority,
    validate_title,
)


class TaskStore(Protocol):
    """The two persistence operations needed by the task service."""

    def load(self) -> TaskState: ...

    def save(self, state: TaskState) -> None: ...


class TaskNotFoundError(ValidationError):
    """The requested task ID is valid but does not exist."""


class TaskService:
    """Reload state for each command and persist only fully validated changes."""

    def __init__(self, store: TaskStore) -> None:
        self.store = store

    def add(self, title: str, priority: str = "normal") -> Task:
        title = validate_title(title)
        priority = validate_priority(priority)
        state = self.store.load()
        task = Task(
            id=state.next_id,
            title=title,
            completed=False,
            priority=priority,
            created_at=datetime.now(UTC),
        )
        self.store.save(
            TaskState(next_id=state.next_id + 1, tasks=[*state.tasks, task])
        )
        return task

    def list_tasks(self, status: str = "pending") -> list[Task]:
        if status not in STATUSES:
            raise ValidationError("Status must be pending, completed, or all.")
        tasks = self.store.load().tasks
        if status == "all":
            return list(tasks)
        return [task for task in tasks if task.completed == (status == "completed")]

    def complete(self, task_id: int) -> Task:
        validate_id(task_id)
        state = self.store.load()
        task = self._find_task(state, task_id)
        if task.completed:
            return task
        completed = replace(task, completed=True, completed_at=datetime.now(UTC))
        self._save_replacement(state, completed)
        return completed

    def edit(
        self, task_id: int, title: str | None = None, priority: str | None = None
    ) -> Task:
        validate_id(task_id)
        if title is None and priority is None:
            raise ValidationError(
                "Provide a new title or --priority when editing a task."
            )
        if title is not None:
            title = validate_title(title)
        if priority is not None:
            priority = validate_priority(priority)
        state = self.store.load()
        task = self._find_task(state, task_id)
        edited = replace(
            task,
            title=task.title if title is None else title,
            priority=task.priority if priority is None else priority,
        )
        self._save_replacement(state, edited)
        return edited

    def delete(self, task_id: int) -> Task:
        validate_id(task_id)
        state = self.store.load()
        task = self._find_task(state, task_id)
        self.store.save(
            TaskState(
                next_id=state.next_id,
                tasks=[existing for existing in state.tasks if existing.id != task_id],
            )
        )
        return task

    @staticmethod
    def _find_task(state: TaskState, task_id: int) -> Task:
        for task in state.tasks:
            if task.id == task_id:
                return task
        raise TaskNotFoundError(f"Task {task_id} was not found.")

    def _save_replacement(self, state: TaskState, updated: Task) -> None:
        tasks = [updated if task.id == updated.id else task for task in state.tasks]
        self.store.save(TaskState(next_id=state.next_id, tasks=tasks))
