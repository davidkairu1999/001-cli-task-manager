"""Validated task records and the versioned JSON document they live in."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

PRIORITIES = ("low", "normal", "high")
STATUSES = ("pending", "completed", "all")
SCHEMA_VERSION = 1
MAX_TITLE_LENGTH = 200


class ValidationError(ValueError):
    """An input or stored record does not meet the application's rules."""


def validate_id(value: object) -> int:
    """Return a positive integer ID, rejecting booleans and coercion."""
    if type(value) is not int or value < 1:
        raise ValidationError("Task ID must be a positive integer.")
    return value


def validate_title(value: object) -> str:
    """Trim ordinary outer spaces and reject empty or unsafe terminal text."""
    if not isinstance(value, str):
        raise ValidationError("Task title must be text.")
    if not value.isprintable() and value:
        raise ValidationError(
            "Task title must not contain control characters or line breaks."
        )
    title = value.strip()
    if not title:
        raise ValidationError("Task title must not be empty.")
    if len(title) > MAX_TITLE_LENGTH:
        raise ValidationError(
            f"Task title must be {MAX_TITLE_LENGTH} characters or fewer."
        )
    return title


def validate_priority(value: object) -> str:
    """Return one of the three explicitly supported priorities."""
    if not isinstance(value, str) or value not in PRIORITIES:
        raise ValidationError("Priority must be low, normal, or high.")
    return value


def _validate_timestamp(value: object, name: str) -> datetime:
    if (
        not isinstance(value, datetime)
        or value.tzinfo is None
        or value.utcoffset() is None
    ):
        raise ValidationError(f"{name} must be a timezone-aware timestamp.")
    try:
        value.astimezone(UTC)
    except OverflowError as error:
        raise ValidationError(
            f"{name} must be within the supported UTC date range."
        ) from error
    return value


def _parse_timestamp(value: object, name: str) -> datetime:
    if not isinstance(value, str):
        raise ValidationError(f"{name} must be an ISO 8601 timestamp string.")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as error:
        raise ValidationError(f"{name} must be a valid ISO 8601 timestamp.") from error
    return _validate_timestamp(parsed, name)


def _require_fields(value: object, fields: set[str], name: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != fields:
        raise ValidationError(f"{name} has missing or unsupported fields.")
    return value


@dataclass(frozen=True)
class Task:
    """An immutable task with a stable ID and explicit lifecycle timestamps."""

    id: int
    title: str
    completed: bool
    priority: str
    created_at: datetime
    completed_at: datetime | None = None

    def __post_init__(self) -> None:
        validate_id(self.id)
        if validate_title(self.title) != self.title:
            raise ValidationError(
                "Stored task titles must not have leading or trailing spaces."
            )
        validate_priority(self.priority)
        if type(self.completed) is not bool:
            raise ValidationError("Task completion status must be true or false.")
        _validate_timestamp(self.created_at, "created_at")
        if self.completed_at is not None:
            _validate_timestamp(self.completed_at, "completed_at")
        if self.completed != (self.completed_at is not None):
            raise ValidationError(
                "Completed tasks need a completion timestamp; pending tasks do not."
            )
        if self.completed_at is not None and self.completed_at < self.created_at:
            raise ValidationError(
                "Completion timestamp cannot be earlier than creation timestamp."
            )

    def to_dict(self) -> dict[str, Any]:
        """Serialize timestamps as UTC ISO 8601 strings with an explicit offset."""
        return {
            "id": self.id,
            "title": self.title,
            "completed": self.completed,
            "priority": self.priority,
            "created_at": self.created_at.astimezone(UTC).isoformat(),
            "completed_at": (
                self.completed_at.astimezone(UTC).isoformat()
                if self.completed_at is not None
                else None
            ),
        }

    @classmethod
    def from_dict(cls, value: object) -> "Task":
        record = _require_fields(
            value,
            {"id", "title", "completed", "priority", "created_at", "completed_at"},
            "Stored task",
        )
        return cls(
            id=record["id"],
            title=record["title"],
            completed=record["completed"],
            priority=record["priority"],
            created_at=_parse_timestamp(record["created_at"], "created_at"),
            completed_at=(
                _parse_timestamp(record["completed_at"], "completed_at")
                if record["completed_at"] is not None
                else None
            ),
        )


@dataclass
class TaskState:
    """The whole document, including an ID counter that survives deletions."""

    next_id: int = 1
    tasks: list[Task] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._validate()

    def _validate(self) -> None:
        validate_id(self.next_id)
        if not isinstance(self.tasks, list) or any(
            not isinstance(task, Task) for task in self.tasks
        ):
            raise ValidationError("Stored tasks must be a list of valid task records.")
        ids = [task.id for task in self.tasks]
        if len(ids) != len(set(ids)):
            raise ValidationError("Stored task IDs must be unique.")
        if ids and self.next_id <= max(ids):
            raise ValidationError(
                "Stored next_id must be greater than every existing task ID."
            )

    def to_dict(self) -> dict[str, Any]:
        self._validate()
        return {
            "version": SCHEMA_VERSION,
            "next_id": self.next_id,
            "tasks": [task.to_dict() for task in self.tasks],
        }

    @classmethod
    def from_dict(cls, value: object) -> "TaskState":
        record = _require_fields(
            value, {"version", "next_id", "tasks"}, "Stored task document"
        )
        if type(record["version"]) is not int or record["version"] != SCHEMA_VERSION:
            raise ValidationError(
                "Unsupported task data version; this application supports version 1."
            )
        if not isinstance(record["tasks"], list):
            raise ValidationError("Stored tasks must be a list.")
        return cls(
            next_id=record["next_id"],
            tasks=[Task.from_dict(task) for task in record["tasks"]],
        )
