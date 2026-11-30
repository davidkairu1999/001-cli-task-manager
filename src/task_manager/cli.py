"""Parse terminal input and present results; persistence lives in storage.py."""

import argparse
import os
import sys
from pathlib import Path

from task_manager import __version__
from task_manager.models import Task, ValidationError
from task_manager.service import TaskNotFoundError, TaskService
from task_manager.storage import JSONStorage, StorageError, default_data_path


def positive_id(value: str) -> int:
    """Require a positive decimal ID before running a command."""
    if not value.isascii() or not value.isdecimal():
        raise argparse.ArgumentTypeError("task ID must be a positive integer")
    try:
        task_id = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("task ID is too long") from error
    if task_id < 1:
        raise argparse.ArgumentTypeError("task ID must be a positive integer")
    return task_id


def data_file(value: str) -> Path:
    """Validate explicit path syntax without touching the filesystem."""
    if not value.strip() or "\0" in value:
        raise argparse.ArgumentTypeError(
            "data file path must not be empty or contain NUL"
        )
    try:
        return Path(value).expanduser()
    except RuntimeError as error:
        raise argparse.ArgumentTypeError(
            "could not resolve the data file path"
        ) from error


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="task",
        description="Manage personal tasks in a validated, persistent JSON file.",
        epilog="Use --data-file PATH before the command, or set TASK_MANAGER_DATA_FILE.",
        allow_abbrev=False,
    )
    parser.add_argument("--version", action="version", version=f"task {__version__}")
    parser.add_argument(
        "--data-file", type=data_file, help="use an isolated task data file"
    )
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="add a pending task", allow_abbrev=False)
    add.add_argument(
        "title", help="a nonempty title of at most 200 printable characters"
    )
    add.add_argument("--priority", choices=("low", "normal", "high"), default="normal")

    listing = commands.add_parser(
        "list", help="list tasks by status", allow_abbrev=False
    )
    listing.add_argument(
        "--status", choices=("pending", "completed", "all"), default="pending"
    )

    complete = commands.add_parser(
        "complete", help="mark a task completed", allow_abbrev=False
    )
    complete.add_argument("id", type=positive_id)

    edit = commands.add_parser(
        "edit", help="change a title or priority", allow_abbrev=False
    )
    edit.add_argument("id", type=positive_id)
    edit.add_argument("title", nargs="?", help="replacement title")
    edit.add_argument("--priority", choices=("low", "normal", "high"))

    delete = commands.add_parser(
        "delete", help="delete a task permanently", allow_abbrev=False
    )
    delete.add_argument("id", type=positive_id)
    return parser


def print_tasks(tasks: list[Task], status: str) -> None:
    if not tasks:
        print("No tasks." if status == "all" else f"No {status} tasks.")
        return
    id_width = max(2, *(len(str(task.id)) for task in tasks))
    print(f"{'ID':<{id_width}}  {'STATUS':<9}  {'PRIORITY':<8}  TITLE")
    for task in tasks:
        task_status = "completed" if task.completed else "pending"
        print(
            f"{task.id:<{id_width}}  {task_status:<9}  {task.priority:<8}  {task.title}"
        )


def main(argv: list[str] | None = None) -> int:
    """Return 0 on success, 1 for operational errors, and 2 for invalid input."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "edit" and args.title is None and args.priority is None:
        parser.error("edit requires a replacement title or --priority")

    try:
        path = args.data_file
        if path is None:
            configured = os.environ.get("TASK_MANAGER_DATA_FILE")
            path = (
                data_file(configured) if configured is not None else default_data_path()
            )
        service = TaskService(JSONStorage(path))
        if args.command == "add":
            task = service.add(args.title, args.priority)
            print(f"Added task {task.id}: {task.title} [{task.priority}]")
        elif args.command == "list":
            print_tasks(service.list_tasks(args.status), args.status)
        elif args.command == "complete":
            task = service.complete(args.id)
            print(f"Completed task {task.id}: {task.title}")
        elif args.command == "edit":
            task = service.edit(args.id, args.title, args.priority)
            print(f"Updated task {task.id}: {task.title} [{task.priority}]")
        elif args.command == "delete":
            task = service.delete(args.id)
            print(f"Deleted task {task.id}: {task.title}")
    except (StorageError, TaskNotFoundError, OSError, RuntimeError) as error:
        print(f"task: error: {error}", file=sys.stderr)
        return 1
    except (ValidationError, argparse.ArgumentTypeError) as error:
        print(f"task: error: {error}", file=sys.stderr)
        return 2
    return 0
