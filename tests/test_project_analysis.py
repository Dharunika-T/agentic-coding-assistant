from unittest.mock import patch

import pytest

from software_factory.agents.project_analysis import run


def test_analysis_returns_three_workflow_artifacts() -> None:
    response = (
        '{"requirements":"criteria","ui_design":"Not needed for this request.",'
        '"database_design":"Not needed for this request."}'
    )
    with patch("software_factory.agents.project_analysis.ask", return_value=response):
        result = run("Add a CLI option", "pyproject.toml")

    assert result == {
        "requirements": "criteria",
        "ui_design": "Not needed for this request.",
        "database_design": "Not needed for this request.",
    }


def test_analysis_rejects_malformed_response_without_retrying() -> None:
    with (
        patch(
            "software_factory.agents.project_analysis.ask",
            return_value="not json",
        ) as ask,
        pytest.raises(RuntimeError, match="invalid JSON"),
    ):
        run("Add a CLI option", "pyproject.toml")

    ask.assert_called_once()
