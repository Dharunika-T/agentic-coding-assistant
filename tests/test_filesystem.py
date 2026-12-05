from pathlib import Path

import pytest

from software_factory.tools.filesystem import (
    create_file,
    edit_file,
    read_file,
    resolve_path,
)


def test_paths_cannot_escape_workspace(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="inside"):
        resolve_path(tmp_path, "../outside.txt")


@pytest.mark.parametrize("name", [".env", ".env.local", "private.pem"])
def test_secret_files_are_not_accessible(tmp_path: Path, name: str) -> None:
    with pytest.raises(ValueError):
        resolve_path(tmp_path, name)


def test_create_does_not_overwrite_existing_file(tmp_path: Path) -> None:
    target = tmp_path / "notes.txt"
    target.write_text("original", encoding="utf-8")

    with pytest.raises(FileExistsError):
        create_file(tmp_path, "notes.txt", "replacement")

    assert target.read_text(encoding="utf-8") == "original"


def test_edit_requires_one_exact_match(tmp_path: Path) -> None:
    (tmp_path / "app.txt").write_text("one one", encoding="utf-8")

    with pytest.raises(ValueError, match="exactly once"):
        edit_file(tmp_path, "app.txt", "one", "two")


def test_read_created_project_file(tmp_path: Path) -> None:
    create_file(tmp_path, "src/app.txt", "hello")

    assert read_file(tmp_path, "src/app.txt") == "hello"

