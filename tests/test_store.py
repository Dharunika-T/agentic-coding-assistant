import sqlite3
from pathlib import Path

from software_factory.models import Artifact
from software_factory.store import save_workflow


def test_workflow_and_artifacts_are_saved_locally(tmp_path: Path) -> None:
    database = tmp_path / "history" / "runs.db"

    run_id = save_workflow(
        database,
        task="Add a feature",
        workspace=tmp_path,
        artifacts=[Artifact("Requirements", "Acceptance criteria")],
        tests_passed=True,
    )

    with sqlite3.connect(database) as connection:
        run = connection.execute(
            "SELECT task, tests_passed FROM workflow_runs WHERE id = ?",
            (run_id,),
        ).fetchone()
        artifact = connection.execute(
            "SELECT stage, content FROM workflow_artifacts WHERE workflow_id = ?",
            (run_id,),
        ).fetchone()

    assert run == ("Add a feature", 1)
    assert artifact == ("Requirements", "Acceptance criteria")

