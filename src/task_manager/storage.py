"""Validated JSON persistence with same-directory atomic file replacement."""

import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

from task_manager.models import TaskState


class StorageError(Exception):
    """The task document could not be read or safely saved."""


def default_data_path() -> Path:
    """Return a user-local path without creating any files or directories."""
    xdg_home = os.environ.get("XDG_DATA_HOME")
    if xdg_home and Path(xdg_home).is_absolute():
        base_directory = Path(xdg_home)
    elif sys.platform == "darwin":
        base_directory = Path.home() / "Library" / "Application Support"
    elif sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data and Path(local_app_data).is_absolute():
            base_directory = Path(local_app_data)
        else:
            base_directory = Path.home() / "AppData" / "Local"
    else:
        base_directory = Path.home() / ".local" / "share"
    return base_directory / "project100-task-manager" / "tasks.json"


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject duplicate JSON keys instead of silently taking the last value."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate object key")
        result[key] = value
    return result


def _reject_nonfinite(value: str) -> None:
    """Python accepts NaN by default, but the task format requires strict JSON."""
    raise ValueError("Non-finite numbers are not valid task data")


class JSONStorage:
    """Read complete snapshots and replace them atomically; no writer locking."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def load(self) -> TaskState:
        """A missing file is empty storage; an unreadable or invalid file is not."""
        try:
            with self.path.open("r", encoding="utf-8") as data_file:
                document = json.load(
                    data_file,
                    object_pairs_hook=_unique_object,
                    parse_constant=_reject_nonfinite,
                )
            return TaskState.from_dict(document)
        except FileNotFoundError:
            return TaskState()
        except (ValueError, RecursionError) as error:
            raise StorageError(
                "Task data is corrupt, invalid, or uses an unsupported format. "
                "Restore a valid backup or choose another data file; nothing was overwritten."
            ) from error
        except OSError as error:
            raise StorageError(
                "Could not read task data. Check the data path and file permissions."
            ) from error

    def save(self, state: TaskState) -> None:
        """Preserve the original file unless a complete replacement is ready."""
        # This check also protects callers that use storage without the service.
        # It does not prevent a second process from writing after this read.
        self.load()
        try:
            document = state.to_dict()
            TaskState.from_dict(document)
            serialized = json.dumps(
                document, ensure_ascii=False, indent=2, allow_nan=False
            )
        except (TypeError, ValueError) as error:
            raise StorageError(
                "Refusing to save invalid task data; nothing was overwritten."
            ) from error

        temporary_path: Path | None = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                prefix=f".{self.path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                temporary_file.write(serialized + "\n")
                temporary_file.flush()
                os.fsync(temporary_file.fileno())
            os.replace(temporary_path, self.path)
            temporary_path = None
        except (OSError, UnicodeError) as error:
            raise StorageError(
                "Could not save task data. Check available space and directory permissions; "
                "the original file was not replaced."
            ) from error
        finally:
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    # The original error remains useful even if cleanup is denied.
                    pass
