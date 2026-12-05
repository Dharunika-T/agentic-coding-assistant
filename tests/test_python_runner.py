from pathlib import Path
from unittest.mock import patch

from software_factory.tools.python_runner import run_tests


def test_tests_are_not_run_without_approval(tmp_path: Path) -> None:
    with patch("software_factory.tools.python_runner.subprocess.run") as run:
        result = run_tests(tmp_path, approval_callback=None)

    run.assert_not_called()
    assert result.approved is False
    assert result.exit_code is None


def test_approved_tests_use_fixed_pytest_command(tmp_path: Path) -> None:
    completed = type(
        "Completed",
        (),
        {"returncode": 0, "stdout": "2 passed", "stderr": ""},
    )()
    with patch(
        "software_factory.tools.python_runner.subprocess.run",
        return_value=completed,
    ) as run:
        result = run_tests(tmp_path, approval_callback=lambda _message: True)

    assert run.call_args.args[0][1:] == ["-m", "pytest", "-q"]
    assert run.call_args.kwargs["shell"] is False
    assert result.exit_code == 0
    assert "2 passed" in result.output

