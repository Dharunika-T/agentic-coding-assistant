from collections.abc import Callable
from pathlib import Path

from software_factory.models import PytestResult
from software_factory.tools.python_runner import run_tests


def run(
    workspace_root: Path,
    approval_callback: Callable[[str], bool] | None,
) -> PytestResult:
    return run_tests(workspace_root, approval_callback)

