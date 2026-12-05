from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Artifact:
    stage: str
    content: str


@dataclass(frozen=True)
class CodingResult:
    report: str
    tool_results: tuple[str, ...]


@dataclass(frozen=True)
class PytestResult:
    output: str
    exit_code: int | None
    approved: bool


@dataclass(frozen=True)
class WorkflowResult:
    run_id: int
    workspace: Path
    artifacts: tuple[Artifact, ...]
    tests_passed: bool | None
    final_summary: str

