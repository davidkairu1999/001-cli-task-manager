"""Storage tests use synthetic data and isolated temporary directories."""

import json
import os
from datetime import UTC, datetime
from pathlib import Path

import pytest

import task_manager.storage as storage_module
from task_manager.models import Task, TaskState
from task_manager.storage import JSONStorage, StorageError, default_data_path


@pytest.fixture
def sample_state() -> TaskState:
    return TaskState(
        next_id=8,
        tasks=[
            Task(
                id=7,
                title="Synthetic test task",
                completed=False,
                priority="high",
                created_at=datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC),
                completed_at=None,
            )
        ],
    )


def test_missing_file_is_empty_without_creating_directories(tmp_path: Path) -> None:
    path = tmp_path / "missing" / "tasks.json"
    state = JSONStorage(path).load()
    assert state == TaskState()
    assert not path.parent.exists()


def test_round_trip_creates_nested_directory_and_keeps_next_id(
    tmp_path: Path, sample_state: TaskState
) -> None:
    path = tmp_path / "nested" / "tasks.json"
    JSONStorage(path).save(sample_state)
    assert JSONStorage(path).load() == sample_state
    document = json.loads(path.read_text(encoding="utf-8"))
    assert document["version"] == 1
    assert document["next_id"] == 8
    assert document["tasks"][0]["created_at"] == "2026-01-02T03:04:05+00:00"
    assert path.read_bytes().endswith(b"\n")


def test_valid_empty_document_preserves_high_water_mark(tmp_path: Path) -> None:
    path = tmp_path / "tasks.json"
    JSONStorage(path).save(TaskState(next_id=42, tasks=[]))
    assert JSONStorage(path).load() == TaskState(next_id=42, tasks=[])


@pytest.mark.parametrize(
    "document",
    [
        "",
        "{",
        "not json",
        "null",
        "[]",
        "{}",
        '{"version":2,"next_id":1,"tasks":[]}',
        '{"version":1,"next_id":1,"tasks":[],"extra":true}',
        '{"version":1,"next_id":true,"tasks":[]}',
        '{"version":1,"next_id":0,"tasks":[]}',
        '{"version":1,"next_id":1,"tasks":[{}]}',
        '{"version":1,"next_id":1,"tasks":{},"tasks":[]}',
        '{"version":1,"next_id":NaN,"tasks":[]}',
        '{"version":1,"next_id":Infinity,"tasks":[]}',
        '{"version":1,"next_id":-Infinity,"tasks":[]}',
    ],
)
def test_invalid_document_is_rejected_without_modification(
    tmp_path: Path, document: str
) -> None:
    path = tmp_path / "tasks.json"
    original = document.encode("utf-8")
    path.write_bytes(original)
    with pytest.raises(
        StorageError, match="corrupt, invalid, or uses an unsupported format"
    ):
        JSONStorage(path).load()
    assert path.read_bytes() == original


def test_invalid_utf8_is_rejected_without_modification(tmp_path: Path) -> None:
    path = tmp_path / "tasks.json"
    path.write_bytes(b"\xff\xfeinvalid")
    with pytest.raises(StorageError, match="corrupt"):
        JSONStorage(path).load()
    assert path.read_bytes() == b"\xff\xfeinvalid"


def test_excessively_nested_json_is_rejected_cleanly(tmp_path: Path) -> None:
    path = tmp_path / "tasks.json"
    path.write_text("[" * 2000 + "]" * 2000, encoding="utf-8")
    with pytest.raises(StorageError, match="corrupt"):
        JSONStorage(path).load()


def test_duplicate_task_field_is_rejected(
    tmp_path: Path, sample_state: TaskState
) -> None:
    path = tmp_path / "tasks.json"
    document = json.dumps(sample_state.to_dict()).replace('"id": 7', '"id": 7, "id": 8')
    path.write_text(document, encoding="utf-8")
    with pytest.raises(StorageError, match="corrupt"):
        JSONStorage(path).load()


def test_direct_save_refuses_to_overwrite_existing_corruption(
    tmp_path: Path, sample_state: TaskState
) -> None:
    path = tmp_path / "tasks.json"
    path.write_text("broken document", encoding="utf-8")
    with pytest.raises(StorageError, match="corrupt"):
        JSONStorage(path).save(sample_state)
    assert path.read_text(encoding="utf-8") == "broken document"
    assert list(tmp_path.glob("*.tmp")) == []


def test_directory_at_file_path_is_read_error(tmp_path: Path) -> None:
    with pytest.raises(StorageError, match="Could not read"):
        JSONStorage(tmp_path).load()


def test_read_permission_failure_is_friendly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_open(*args: object, **kwargs: object) -> None:
        raise PermissionError("synthetic filesystem denial")

    monkeypatch.setattr(Path, "open", fail_open)
    with pytest.raises(StorageError, match="file permissions"):
        JSONStorage(tmp_path / "tasks.json").load()


def test_atomic_replace_receives_complete_same_directory_file(
    tmp_path: Path, sample_state: TaskState, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "tasks.json"
    JSONStorage(path).save(TaskState())
    original = path.read_bytes()
    real_replace = os.replace
    calls: list[Path] = []

    def inspect_replace(source: Path, destination: Path) -> None:
        assert source.parent == destination.parent == tmp_path
        assert source != destination
        assert destination.read_bytes() == original
        assert json.loads(source.read_text(encoding="utf-8")) == sample_state.to_dict()
        calls.append(source)
        real_replace(source, destination)

    monkeypatch.setattr(storage_module.os, "replace", inspect_replace)
    JSONStorage(path).save(sample_state)
    assert len(calls) == 1
    assert not calls[0].exists()
    assert JSONStorage(path).load() == sample_state


@pytest.mark.parametrize("operation", ["temporary", "fsync", "replace"])
def test_atomic_write_failures_preserve_original_and_clean_temporary_files(
    tmp_path: Path,
    sample_state: TaskState,
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
) -> None:
    path = tmp_path / "tasks.json"
    JSONStorage(path).save(TaskState())
    original = path.read_bytes()

    def fail(*args: object, **kwargs: object) -> None:
        raise OSError("synthetic write failure")

    if operation == "temporary":
        monkeypatch.setattr(storage_module.tempfile, "NamedTemporaryFile", fail)
    else:
        monkeypatch.setattr(storage_module.os, operation, fail)
    with pytest.raises(StorageError, match="original file was not replaced"):
        JSONStorage(path).save(sample_state)
    assert path.read_bytes() == original
    assert list(tmp_path.iterdir()) == [path]


def test_failed_first_save_does_not_create_task_file(
    tmp_path: Path, sample_state: TaskState, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "tasks.json"

    def fail_replace(*args: object, **kwargs: object) -> None:
        raise OSError("synthetic replace failure")

    monkeypatch.setattr(storage_module.os, "replace", fail_replace)
    with pytest.raises(StorageError):
        JSONStorage(path).save(sample_state)
    assert not path.exists()
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("operation", ["write", "flush"])
def test_buffered_write_failure_preserves_original_and_cleans_up(
    tmp_path: Path,
    sample_state: TaskState,
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
) -> None:
    path = tmp_path / "tasks.json"
    JSONStorage(path).save(TaskState())
    original = path.read_bytes()
    real_temporary_file = storage_module.tempfile.NamedTemporaryFile

    def failing_temporary_file(*args: object, **kwargs: object):
        temporary_file = real_temporary_file(*args, **kwargs)

        def fail(*args: object, **kwargs: object) -> None:
            raise OSError("synthetic buffered write failure")

        setattr(temporary_file, operation, fail)
        return temporary_file

    monkeypatch.setattr(
        storage_module.tempfile, "NamedTemporaryFile", failing_temporary_file
    )
    with pytest.raises(StorageError, match="original file was not replaced"):
        JSONStorage(path).save(sample_state)
    assert path.read_bytes() == original
    assert list(tmp_path.iterdir()) == [path]


def test_cleanup_failure_preserves_original_and_reports_write_error(
    tmp_path: Path, sample_state: TaskState, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "tasks.json"
    JSONStorage(path).save(TaskState())
    original = path.read_bytes()

    def fail_replace(*args: object, **kwargs: object) -> None:
        raise OSError("synthetic replace failure")

    def fail_unlink(*args: object, **kwargs: object) -> None:
        raise PermissionError("synthetic cleanup denial")

    monkeypatch.setattr(storage_module.os, "replace", fail_replace)
    monkeypatch.setattr(Path, "unlink", fail_unlink)
    with pytest.raises(StorageError, match="original file was not replaced"):
        JSONStorage(path).save(sample_state)
    assert path.read_bytes() == original
    assert len(list(tmp_path.glob(".*.tmp"))) == 1


def test_parent_creation_failure_is_friendly(
    tmp_path: Path, sample_state: TaskState, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_mkdir(*args: object, **kwargs: object) -> None:
        raise PermissionError("synthetic mkdir failure")

    monkeypatch.setattr(Path, "mkdir", fail_mkdir)
    with pytest.raises(StorageError, match="Could not save"):
        JSONStorage(tmp_path / "new" / "tasks.json").save(sample_state)


def test_invalid_in_memory_state_cannot_replace_valid_file(
    tmp_path: Path, sample_state: TaskState
) -> None:
    path = tmp_path / "tasks.json"
    JSONStorage(path).save(sample_state)
    original = path.read_bytes()
    sample_state.tasks.append(sample_state.tasks[0])
    with pytest.raises(StorageError, match="Refusing to save invalid"):
        JSONStorage(path).save(sample_state)
    assert path.read_bytes() == original


def test_serialization_failure_happens_before_writing(
    tmp_path: Path, sample_state: TaskState, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "tasks.json"
    JSONStorage(path).save(TaskState())
    original = path.read_bytes()

    def fail_dump(*args: object, **kwargs: object) -> str:
        raise TypeError("synthetic serialization failure")

    monkeypatch.setattr(storage_module.json, "dumps", fail_dump)
    with pytest.raises(StorageError, match="Refusing to save invalid"):
        JSONStorage(path).save(sample_state)
    assert path.read_bytes() == original
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.skipif(os.name == "nt", reason="POSIX file modes do not apply to Windows")
def test_new_data_file_permissions_are_owner_only(
    tmp_path: Path, sample_state: TaskState
) -> None:
    path = tmp_path / "tasks.json"
    JSONStorage(path).save(sample_state)
    assert path.stat().st_mode & 0o777 == 0o600


def test_default_respects_absolute_xdg_without_creating_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    assert (
        default_data_path()
        == tmp_path / "xdg" / "project100-task-manager" / "tasks.json"
    )
    assert not (tmp_path / "xdg").exists()


@pytest.mark.parametrize(
    ("platform", "relative_path"),
    [
        ("linux", ".local/share/project100-task-manager/tasks.json"),
        ("darwin", "Library/Application Support/project100-task-manager/tasks.json"),
        ("win32", "AppData/Local/project100-task-manager/tasks.json"),
    ],
)
def test_platform_defaults_ignore_relative_environment_paths(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    platform: str,
    relative_path: str,
) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", "relative-xdg")
    monkeypatch.setenv("LOCALAPPDATA", "relative-local-app-data")
    monkeypatch.setattr(storage_module.sys, "platform", platform)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert default_data_path() == tmp_path / relative_path


def test_windows_absolute_local_app_data(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "windows-data"))
    monkeypatch.setattr(storage_module.sys, "platform", "win32")
    assert (
        default_data_path()
        == tmp_path / "windows-data" / "project100-task-manager" / "tasks.json"
    )
