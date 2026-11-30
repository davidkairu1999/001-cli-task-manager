"""Exercise parsing, user-visible output and independent installed processes."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from task_manager import cli


@pytest.fixture(autouse=True)
def isolated_data(tmp_path, monkeypatch):
    """No test command can fall back to someone's personal task database."""
    path = tmp_path / "tasks.json"
    monkeypatch.setenv("TASK_MANAGER_DATA_FILE", str(path))
    return path


def test_add_edit_complete_list_delete(isolated_data, capsys):
    assert cli.main(["add", "  Study Python  "]) == 0
    assert capsys.readouterr().out == "Added task 1: Study Python [normal]\n"
    assert cli.main(["edit", "1", "Study Python and Git", "--priority", "high"]) == 0
    assert "Updated task 1: Study Python and Git [high]" in capsys.readouterr().out
    assert cli.main(["list"]) == 0
    assert "pending" in capsys.readouterr().out
    assert cli.main(["complete", "1"]) == 0
    assert "Completed task 1" in capsys.readouterr().out
    assert cli.main(["list"]) == 0
    assert capsys.readouterr().out == "No pending tasks.\n"
    assert cli.main(["list", "--status", "completed"]) == 0
    assert "Study Python and Git" in capsys.readouterr().out
    assert cli.main(["delete", "1"]) == 0
    assert "Deleted task 1" in capsys.readouterr().out
    assert json.loads(isolated_data.read_text())["next_id"] == 2


def test_priority_only_edit_and_status_views(capsys):
    cli.main(["add", "First", "--priority", "low"])
    cli.main(["add", "Second"])
    cli.main(["edit", "1", "--priority", "high"])
    cli.main(["complete", "2"])
    capsys.readouterr()
    assert cli.main(["list", "--status", "all"]) == 0
    output = capsys.readouterr().out
    assert all(
        value in output for value in ["First", "Second", "pending", "completed", "high"]
    )
    assert cli.main(["list", "--status", "completed"]) == 0
    output = capsys.readouterr().out
    assert "Second" in output and "First" not in output


@pytest.mark.parametrize("status", ["pending", "completed", "all"])
def test_missing_file_lists_empty_without_creating_data(status, isolated_data, capsys):
    assert cli.main(["list", "--status", status]) == 0
    output = capsys.readouterr()
    assert "No " in output.out and not output.err
    assert not isolated_data.exists()


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["unknown"],
        ["add"],
        ["complete", "0"],
        ["complete", "-2"],
        ["delete", "abc"],
        ["edit", "1"],
        ["add", "x", "--priority", "urgent"],
        ["edit", "1", "--priority", "HIGH"],
        ["list", "--status", "done"],
        ["list", "--priority", "high"],
        ["add", "x", "--pri", "low"],
        ["complete", "１２"],
        ["complete", "1.5"],
        ["complete", "9" * 4400],
        ["--data-file", "", "list"],
        ["--data-file", "\0", "list"],
    ],
)
def test_invalid_commands_exit_two_without_writing(args, isolated_data, capsys):
    with pytest.raises(SystemExit) as error:
        cli.main(args)
    assert error.value.code == 2
    output = capsys.readouterr()
    assert "error:" in output.err and "Traceback" not in output.err
    assert not isolated_data.exists()


@pytest.mark.parametrize("title", ["", "   ", "A\nB", "\x1b[31munsafe", "x" * 201])
def test_invalid_titles_have_friendly_errors(title, isolated_data, capsys):
    assert cli.main(["add", title]) == 2
    assert "error:" in capsys.readouterr().err
    assert not isolated_data.exists()


@pytest.mark.parametrize("command", ["complete", "delete", "edit"])
def test_missing_task_exits_one(command, capsys):
    args = [command, "99"] + (["New title"] if command == "edit" else [])
    assert cli.main(args) == 1
    assert "was not found" in capsys.readouterr().err


@pytest.mark.parametrize(
    "content", ["{broken", '{"version": 2, "next_id": 1, "tasks": []}']
)
def test_corrupt_or_unsupported_data_is_not_overwritten(content, isolated_data, capsys):
    isolated_data.write_text(content)
    assert cli.main(["add", "Synthetic task"]) == 1
    assert isolated_data.read_text() == content
    output = capsys.readouterr()
    assert "error:" in output.err and "Traceback" not in output.err


def test_explicit_data_file_overrides_environment(tmp_path, isolated_data, capsys):
    chosen = tmp_path / "other.json"
    assert cli.main(["--data-file", str(chosen), "add", "Isolated"]) == 0
    assert chosen.exists() and not isolated_data.exists()
    assert "Added task 1" in capsys.readouterr().out


def test_empty_environment_path_is_invalid_but_explicit_path_wins(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setenv("TASK_MANAGER_DATA_FILE", "")
    assert cli.main(["list"]) == 2
    assert "path must not be empty" in capsys.readouterr().err
    assert cli.main(["--data-file", str(tmp_path / "valid.json"), "list"]) == 0


def test_default_location_is_used_when_no_override(tmp_path, monkeypatch):
    path = tmp_path / "default.json"
    monkeypatch.delenv("TASK_MANAGER_DATA_FILE")
    monkeypatch.setattr(cli, "default_data_path", lambda: path)
    assert cli.main(["add", "Default path test"]) == 0
    assert path.exists()


def test_directory_is_not_a_valid_data_file(tmp_path, capsys):
    assert cli.main(["--data-file", str(tmp_path), "list"]) == 1
    assert "error:" in capsys.readouterr().err


def test_unresolvable_home_has_a_readable_path_error(monkeypatch):
    def unavailable(_path):
        raise RuntimeError("Home unavailable")

    monkeypatch.setattr(Path, "expanduser", unavailable)
    with pytest.raises(argparse.ArgumentTypeError, match="could not resolve"):
        cli.data_file("~/tasks.json")


@pytest.mark.parametrize("flag", ["--help", "--version"])
def test_help_and_version_do_not_touch_storage(flag, isolated_data, capsys):
    with pytest.raises(SystemExit) as error:
        cli.main([flag])
    assert error.value.code == 0
    assert "task" in capsys.readouterr().out
    assert not isolated_data.exists()


def test_installed_executable_persists_across_separate_processes(tmp_path):
    executable = Path(sys.executable).with_name(
        "task.exe" if os.name == "nt" else "task"
    )
    path = tmp_path / "process-data.json"

    def run(*args):
        return subprocess.run(
            [str(executable), "--data-file", str(path), *args],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            check=False,
        )

    assert run("add", "First", "--priority", "high").returncode == 0
    assert run("add", "Second").returncode == 0
    assert "Deleted task 2" in run("delete", "2").stdout
    assert "Added task 3" in run("add", "Third").stdout
    assert run("edit", "1", "First revised", "--priority", "low").returncode == 0
    assert run("complete", "1").returncode == 0
    listing = run("list", "--status", "all")
    assert listing.returncode == 0 and listing.stderr == ""
    assert "First revised" in listing.stdout and "Third" in listing.stdout
    assert "Second" not in listing.stdout
    data = json.loads(path.read_text())
    assert data["next_id"] == 4
    assert [task["id"] for task in data["tasks"]] == [1, 3]
    assert data["tasks"][0]["completed_at"].endswith("+00:00")
    missing = run("complete", "2")
    assert missing.returncode == 1 and "was not found" in missing.stderr
    module = subprocess.run(
        [
            sys.executable,
            "-m",
            "task_manager",
            "--data-file",
            str(path),
            "list",
            "--status",
            "all",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert module.returncode == 0 and module.stdout == listing.stdout
