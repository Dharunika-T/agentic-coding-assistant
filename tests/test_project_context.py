from pathlib import Path

from software_factory.tools.project_context import summarize_project


def test_project_context_is_compact_and_includes_key_files(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
    for index in range(50):
        (tmp_path / f"module_{index:02}.py").touch()

    summary = summarize_project(tmp_path)

    assert "pyproject.toml" in summary
    assert "51 listed files" in summary
    assert "[Omitted 11 additional paths]" in summary
    assert "module_49.py" not in summary
