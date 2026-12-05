from pathlib import Path
from unittest.mock import patch

from software_factory.manager import run_workflow
from software_factory.models import CodingResult, PytestResult


def test_workflow_runs_agents_and_saves_documentation(tmp_path: Path) -> None:
    with (
        patch("software_factory.manager.requirements.run", return_value="criteria"),
        patch("software_factory.manager.ui_designer.run", return_value="UI plan"),
        patch("software_factory.manager.database.run", return_value="data plan"),
        patch(
            "software_factory.manager.coding.run",
            return_value=CodingResult("implemented", ()),
        ) as coding_run,
        patch(
            "software_factory.manager.testing.run",
            return_value=PytestResult("2 passed", 0, True),
        ),
        patch(
            "software_factory.manager.documentation.run",
            return_value="# Project guide",
        ),
    ):
        result = run_workflow(
            "Add a feature",
            workspace_root=tmp_path,
            approval_callback=lambda _message: True,
            store_path=tmp_path / "workflow-history.db",
        )

    assert coding_run.call_args.args[0] == "Add a feature"
    assert result.tests_passed is True
    assert (tmp_path / "docs" / "PROJECT_GUIDE.md").read_text(
        encoding="utf-8"
    ) == "# Project guide"
    assert [artifact.stage for artifact in result.artifacts[:4]] == [
        "Requirements",
        "UI design",
        "Database design",
        "Coding",
    ]


def test_workflow_uses_bounded_debug_fix_and_retest(tmp_path: Path) -> None:
    test_results = [
        PytestResult("one test failed", 1, True),
        PytestResult("all tests passed", 0, True),
    ]
    with (
        patch("software_factory.manager.requirements.run", return_value="criteria"),
        patch("software_factory.manager.ui_designer.run", return_value="UI plan"),
        patch("software_factory.manager.database.run", return_value="data plan"),
        patch(
            "software_factory.manager.coding.run",
            side_effect=[
                CodingResult("initial implementation", ()),
                CodingResult("fixed implementation", ()),
            ],
        ) as coding_run,
        patch(
            "software_factory.manager.testing.run",
            side_effect=test_results,
        ) as testing_run,
        patch("software_factory.manager.debugging.run", return_value="fix the assertion"),
        patch(
            "software_factory.manager.documentation.run",
            return_value="# Project guide",
        ) as documentation_run,
    ):
        result = run_workflow(
            "Add a feature",
            workspace_root=tmp_path,
            approval_callback=lambda _message: True,
            store_path=tmp_path / "workflow-history.db",
        )

    assert result.tests_passed is True
    assert coding_run.call_count == 2
    assert testing_run.call_count == 2
    assert documentation_run.call_count == 2
    assert any(artifact.stage == "Debugging" for artifact in result.artifacts)

