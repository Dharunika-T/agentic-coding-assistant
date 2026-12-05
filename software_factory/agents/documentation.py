from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from software_factory.llm import ask
from software_factory.models import Artifact
from software_factory.tools.filesystem import list_files

SYSTEM_PROMPT = """You are the Documentation Agent. Draft a concise user guide in
Markdown based on the request, the actual project file listing, and the supplied
implementation/design artifacts. Do not claim tests passed unless the supplied
evidence says they did. Do not claim to have edited files."""


def run(
    task: str,
    artifacts: Sequence[Artifact],
    workspace_root: Path,
) -> str:
    context = "\n\n".join(
        f"### {artifact.stage}\n{artifact.content}" for artifact in artifacts
    )
    return ask(
        SYSTEM_PROMPT,
        f"Request:\n{task}\n\nProject files:\n{list_files(workspace_root)}"
        f"\n\nWorkflow artifacts:\n{context}",
    )

