from pathlib import Path

import pytest

from software_factory.memory_store import ProjectMemoryStore, validate_memory_content


def test_project_memory_store_saves_workspace_scoped_summary(tmp_path: Path) -> None:
    store = ProjectMemoryStore(tmp_path)

    entry = store.add("Use FastAPI for the service.")
    summary = store.add_conversation_summary(
        "Request: add a contact form. Result: tests passed."
    )

    assert entry.content == "Use FastAPI for the service."
    assert summary.content.startswith("Request:")
    assert (tmp_path / "memory" / "project_memory.db").is_file()


def test_memory_rejects_secret_like_content() -> None:
    with pytest.raises(ValueError, match="secret"):
        validate_memory_content("API_KEY=abcdefghijkl")
