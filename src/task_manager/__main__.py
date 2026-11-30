"""Support ``python -m task_manager`` as well as the installed ``task`` command."""

from task_manager.cli import main

raise SystemExit(main())
