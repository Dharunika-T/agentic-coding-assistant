from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from software_factory.llm import ask
from software_factory.models import Artifact
from software_factory.tools.project_context import summarize_project

SYSTEM_PROMPT = """You are the Documentation Agent. Draft a concise user guide in
Markdown based on the request, the actual project file listing, and the supplied
implementation/design artifacts. Do not claim tests passed unless the supplied
evidence says they did. Do not claim to have edited files."""
MAX_ARTIFACT_CHARACTERS = 1_200


def _artifact_context(artifacts: Sequence[Artifact]) -> str:
    sections = []
    for artifact in artifacts:
        content = artifact.content.strip()
        if len(content) > MAX_ARTIFACT_CHARACTERS:
            content = content[:MAX_ARTIFACT_CHARACTERS] + "\n[Truncated]"
        sections.append(f"### {artifact.stage}\n{content}")
    return "\n\n".join(sections)


def run_local(
    task: str,
    artifacts: Sequence[Artifact],
    workspace_root: Path,
    tests_passed: bool | None,
) -> str:
    implementation = next(
        (
            artifact.content.strip()
            for artifact in reversed(artifacts)
            if artifact.stage == "Coding"
            or artifact.stage.startswith("Coding correction")
        ),
        "No coding summary was recorded.",
    )
    if len(implementation) > MAX_ARTIFACT_CHARACTERS:
        implementation = implementation[:MAX_ARTIFACT_CHARACTERS] + "\n[Truncated]"

    if tests_passed is True:
        test_status = "Passed."
    elif tests_passed is False:
        test_status = "Failed after the bounded fix attempts."
    else:
        test_status = "Not verified."

    return (
        "# Project Guide\n\n"
        "## Request\n"
        f"{task.strip()}\n\n"
        "## Implementation summary\n"
        f"{implementation}\n\n"
        "## Project structure\n"
        f"{summarize_project(workspace_root)}\n\n"
        "## Validation\n"
        f"Tests: {test_status}\n"
    )


def run(
    task: str,
    artifacts: Sequence[Artifact],
    workspace_root: Path,
) -> str:
    return ask(
        SYSTEM_PROMPT,
        f"Request:\n{task}\n\nProject context:\n"
        f"{summarize_project(workspace_root)}\n\n"
        f"Workflow artifacts:\n{_artifact_context(artifacts)}",
    )

