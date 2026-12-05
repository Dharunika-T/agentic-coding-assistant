from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from software_factory.models import PytestResult

MAX_OUTPUT_CHARACTERS = 12_000
TEST_TIMEOUT_SECONDS = 120


def _limited_output(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    if len(value) <= MAX_OUTPUT_CHARACTERS:
        return value
    return value[:MAX_OUTPUT_CHARACTERS] + "\n[Output truncated.]"


def run_tests(
    workspace_root: Path,
    approval_callback: Callable[[str], bool] | None,
) -> PytestResult:
    command = [sys.executable, "-m", "pytest", "-q"]
    description = (
        "This runs the target project's pytest suite. Tests may execute arbitrary "
        "Python code with your account's permissions; this is not a sandbox."
    )
    if approval_callback is None:
        return PytestResult(
            "Execution denied: no approval callback is configured.",
            exit_code=None,
            approved=False,
        )
    if not approval_callback(description):
        return PytestResult(
            "Execution cancelled by user.", exit_code=None, approved=False
        )

    try:
        result = subprocess.run(
            command,
            cwd=workspace_root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TEST_TIMEOUT_SECONDS,
            shell=False,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        stdout = _limited_output(error.stdout)
        stderr = _limited_output(error.stderr)
        return PytestResult(
            "Tests timed out.\n"
            f"stdout:\n{stdout}\nstderr:\n{stderr}",
            exit_code=None,
            approved=True,
        )
    except OSError as error:
        return PytestResult(
            f"Could not start pytest: {error}",
            exit_code=None,
            approved=True,
        )

    return PytestResult(
        f"exit_code={result.returncode}\n"
        f"stdout:\n{_limited_output(result.stdout)}\n"
        f"stderr:\n{_limited_output(result.stderr)}",
        exit_code=result.returncode,
        approved=True,
    )

