from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from software_factory.agents import (
    coding,
    database,
    debugging,
    documentation,
    requirements,
    testing,
    ui_designer,
)
from software_factory.models import Artifact, WorkflowResult
from software_factory.store import save_workflow
from software_factory.tools.filesystem import create_file

MAX_DEBUG_FIXES = 2
DEFAULT_STORE_PATH = Path(__file__).resolve().parents[1] / "data" / "workflows.db"
ProgressCallback = Callable[[str], None]
ApprovalCallback = Callable[[str], bool]


def _announce(callback: ProgressCallback | None, stage: str) -> None:
    if callback is not None:
        callback(stage)


def _final_summary(
    artifacts: list[Artifact],
    tests_passed: bool | None,
    documentation_saved: str,
) -> str:
    lines = ["# Software Factory Result", "", "## Workflow stages"]
    for artifact in artifacts:
        preview = artifact.content.strip()
        lines.extend(
            [
                "",
                f"### {artifact.stage}",
                preview if len(preview) <= 1200 else preview[:1200] + "\n[Truncated]",
            ]
        )
    if tests_passed is True:
        test_status = "passed"
    elif tests_passed is False:
        test_status = "failed after the bounded fix attempts"
    else:
        test_status = "not verified (approval was declined or the test command could not run)"
    lines.extend(
        [
            "",
            "## Overall result",
            f"Tests {test_status}.",
            documentation_saved,
        ]
    )
    return "\n".join(lines)


def run_workflow(
    task: str,
    *,
    workspace_root: Path,
    approval_callback: ApprovalCallback | None = None,
    progress_callback: ProgressCallback | None = None,
    store_path: Path | None = None,
) -> WorkflowResult:
    if not task.strip():
        raise ValueError("A non-empty project request is required.")
    workspace = workspace_root.resolve()
    if not workspace.is_dir():
        raise ValueError(f"Workspace folder does not exist: {workspace}")

    artifacts: list[Artifact] = []
    _announce(progress_callback, "1/4: Requirement, UI, and Database agents (parallel)")
    with ThreadPoolExecutor(max_workers=3) as pool:
        requirement_future = pool.submit(requirements.run, task)
        ui_future = pool.submit(ui_designer.run, task)
        database_future = pool.submit(database.run, task)
        requirement_output = requirement_future.result()
        ui_output = ui_future.result()
        database_output = database_future.result()
    artifacts.extend(
        [
            Artifact("Requirements", requirement_output),
            Artifact("UI design", ui_output),
            Artifact("Database design", database_output),
        ]
    )

    _announce(progress_callback, "2/4: Coding Agent")
    coding_result = coding.run(task, artifacts, workspace)
    artifacts.append(Artifact("Coding", coding_result.report))
    for result in coding_result.tool_results:
        artifacts.append(Artifact("Coding tool", result))

    _announce(progress_callback, "3/4: Testing and Documentation agents (parallel)")
    with ThreadPoolExecutor(max_workers=2) as pool:
        test_future = pool.submit(testing.run, workspace, approval_callback)
        documentation_future = pool.submit(
            documentation.run, task, list(artifacts), workspace
        )
        test_result = test_future.result()
        documentation_draft = documentation_future.result()
    artifacts.append(Artifact("Testing", test_result.output))

    for retry in range(1, MAX_DEBUG_FIXES + 1):
        if test_result.exit_code in {None, 0}:
            break
        _announce(
            progress_callback,
            f"Debugging and coding correction {retry}/{MAX_DEBUG_FIXES}",
        )
        debug_output = debugging.run(task, test_result.output)
        artifacts.append(Artifact("Debugging", debug_output))
        coding_result = coding.run(
            task,
            [*artifacts, Artifact("Test failure evidence", test_result.output)],
            workspace,
        )
        artifacts.append(Artifact(f"Coding correction {retry}", coding_result.report))
        for result in coding_result.tool_results:
            artifacts.append(Artifact("Coding tool", result))
        _announce(progress_callback, f"Retesting correction {retry}/{MAX_DEBUG_FIXES}")
        test_result = testing.run(workspace, approval_callback)
        artifacts.append(Artifact(f"Retest {retry}", test_result.output))
        if test_result.exit_code is None:
            break
        documentation_draft = documentation.run(task, list(artifacts), workspace)

    tests_passed = (
        test_result.exit_code == 0 if test_result.exit_code is not None else None
    )
    _announce(progress_callback, "4/4: Save documentation and assemble final project")
    documentation_status = ""
    try:
        documentation_status = create_file(
            workspace, "docs/PROJECT_GUIDE.md", documentation_draft
        )
    except FileExistsError:
        documentation_status = (
            "Documentation draft is included above; "
            "docs/PROJECT_GUIDE.md already exists and was not overwritten."
        )
    artifacts.append(Artifact("Documentation", documentation_draft))
    artifacts.append(Artifact("Documentation file", documentation_status))
    run_id = save_workflow(
        store_path or DEFAULT_STORE_PATH,
        task=task,
        workspace=workspace,
        artifacts=artifacts,
        tests_passed=tests_passed,
    )
    final_summary = _final_summary(artifacts, tests_passed, documentation_status)

    return WorkflowResult(
        run_id=run_id,
        workspace=workspace,
        artifacts=tuple(artifacts),
        tests_passed=tests_passed,
        final_summary=f"Workflow run #{run_id}\n\n{final_summary}",
    )

