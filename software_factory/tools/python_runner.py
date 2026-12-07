from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from software_factory.models import PytestResult

MAX_OUTPUT_CHARACTERS = 12_000
TEST_TIMEOUT_SECONDS = 120
PYTHON_TIMEOUT_SECONDS = 60
RUFF_FIXABLE_PATTERN = re.compile(
    r"\[\*\]\s+\d+ fixable with (?:the )?`?--fix`?(?: option)?"
)
EXIT_CODE_PATTERN = re.compile(r"exit_code=(-?\d+)")


@dataclass(frozen=True)
class PythonFileCheckResult:
    report: str
    unresolved: bool
    approved: bool


PYTHON_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "run_python_file",
            "description": "Run an existing project Python file after approval.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_tests",
            "description": "Run the fixed pytest suite after approval.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_ruff_check",
            "description": "Run a report-only Ruff check after approval.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": [],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_mypy_check",
            "description": "Run a report-only mypy check after approval.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": [],
                "additionalProperties": False,
            },
        },
    },
]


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


def _run_command(
    workspace_root: Path,
    command: Sequence[str],
    *,
    approval_callback: Callable[[str], bool] | None,
    description: str,
) -> str:
    display_command = subprocess.list2cmdline(list(command))
    if approval_callback is None:
        return f"Execution denied: no approval callback is configured. {display_command}"
    if not approval_callback(f"{description}\n{display_command}"):
        return f"Execution cancelled by user: {display_command}"
    try:
        result = subprocess.run(
            list(command),
            cwd=workspace_root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=PYTHON_TIMEOUT_SECONDS,
            shell=False,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        stdout = _limited_output(error.stdout)
        stderr = _limited_output(error.stderr)
        return (
            f"Execution timed out after {PYTHON_TIMEOUT_SECONDS} seconds: "
            f"{display_command}\nstdout:\n{stdout}\nstderr:\n{stderr}"
        )
    except OSError as error:
        return f"Could not start command {display_command}: {error}"
    return (
        f"Command completed with exit_code={result.returncode}: {display_command}\n"
        f"stdout:\n{_limited_output(result.stdout)}\n"
        f"stderr:\n{_limited_output(result.stderr)}"
    )


def run_python_file(
    workspace_root: Path,
    path: str,
    *,
    approval_callback: Callable[[str], bool] | None,
) -> str:
    from software_factory.tools.filesystem import resolve_path

    try:
        target = resolve_path(workspace_root, path)
    except (OSError, ValueError) as error:
        return f"Tool error: {error}"
    if not target.is_file() or target.suffix.lower() != ".py":
        return "Tool error: path must be an existing Python file in the workspace."
    relative_path = target.relative_to(workspace_root.resolve())
    return _run_command(
        workspace_root,
        [sys.executable, str(relative_path)],
        approval_callback=approval_callback,
        description=(
            "Python execution is not sandboxed. Approved code runs with your "
            f"operating-system permissions. Run {relative_path.as_posix()}?"
        ),
    )


def _checker_target(workspace_root: Path, path: str | None) -> str | None:
    if path is None:
        return "."
    from software_factory.tools.filesystem import resolve_path

    try:
        target = resolve_path(workspace_root, path)
    except (OSError, ValueError):
        return None
    if not target.is_file() or target.suffix.lower() != ".py":
        return None
    return target.relative_to(workspace_root.resolve()).as_posix()


def run_ruff_check(
    workspace_root: Path,
    *,
    approval_callback: Callable[[str], bool] | None,
    path: str | None = None,
) -> str:
    target = _checker_target(workspace_root, path)
    if target is None:
        return "Tool error: checker path must be an existing project Python file."
    return _run_command(
        workspace_root,
        [sys.executable, "-m", "ruff", "check", target],
        approval_callback=approval_callback,
        description=f"Run Ruff's report-only lint check on {target}.",
    )


def run_mypy_check(
    workspace_root: Path,
    *,
    approval_callback: Callable[[str], bool] | None,
    path: str | None = None,
) -> str:
    target = _checker_target(workspace_root, path)
    if target is None:
        return "Tool error: checker path must be an existing project Python file."
    return _run_command(
        workspace_root,
        [sys.executable, "-m", "mypy", target],
        approval_callback=approval_callback,
        description=f"Run mypy's static type check on {target}.",
    )


def _has_checker_findings(result: str) -> bool:
    match = EXIT_CODE_PATTERN.search(result)
    return match is not None and int(match.group(1)) == 1


def check_changed_python_file(
    workspace_root: Path,
    path: str,
    *,
    approval_callback: Callable[[str], bool] | None,
) -> PythonFileCheckResult:
    target = _checker_target(workspace_root, path)
    if target is None:
        return PythonFileCheckResult(
            "Tool error: checker path must be an existing project Python file.",
            unresolved=False,
            approved=False,
        )
    if approval_callback is None or not approval_callback(
        "Run Ruff and mypy on "
        f"{target}, apply Ruff-supported fixes, and allow up to two AI edits "
        "if checker findings remain?"
    ):
        return PythonFileCheckResult(
            "The user declined the Python check-and-fix cycle; no checkers or "
            "automatic fixes were run.",
            unresolved=False,
            approved=False,
        )

    approved = lambda _description: True
    ruff_result = _run_command(
        workspace_root,
        [sys.executable, "-m", "ruff", "check", target],
        approval_callback=approved,
        description=f"Run Ruff's report-only lint check on {target}.",
    )
    results = [f"Ruff check:\n{ruff_result}"]
    if _has_checker_findings(ruff_result) and RUFF_FIXABLE_PATTERN.search(ruff_result):
        fix_result = _run_command(
            workspace_root,
            [sys.executable, "-m", "ruff", "check", "--fix", target],
            approval_callback=approved,
            description=f"Apply Ruff-supported fixes to {target}.",
        )
        results.append(f"Ruff supported auto-fixes:\n{fix_result}")
        ruff_result = _run_command(
            workspace_root,
            [sys.executable, "-m", "ruff", "check", target],
            approval_callback=approved,
            description=f"Recheck {target} with Ruff.",
        )
        results.append(f"Ruff recheck:\n{ruff_result}")

    mypy_result = _run_command(
        workspace_root,
        [sys.executable, "-m", "mypy", target],
        approval_callback=approved,
        description=f"Run mypy's static type check on {target}.",
    )
    results.append(f"mypy check:\n{mypy_result}")
    unresolved = _has_checker_findings(ruff_result) or _has_checker_findings(mypy_result)
    return PythonFileCheckResult(
        report="\n\n".join(results),
        unresolved=unresolved,
        approved=True,
    )

