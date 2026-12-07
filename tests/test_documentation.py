from pathlib import Path

from software_factory.agents.documentation import run_local
from software_factory.models import Artifact


def test_local_documentation_uses_project_facts_and_test_result(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("# Example", encoding="utf-8")

    guide = run_local(
        "Add a command-line option",
        [Artifact("Coding", "Added --verbose.")],
        tmp_path,
        tests_passed=True,
    )

    assert "Add a command-line option" in guide
    assert "Added --verbose." in guide
    assert "README.md" in guide
    assert "Tests: Passed." in guide
