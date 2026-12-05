from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from pathlib import Path

from software_factory.models import Artifact


def save_workflow(
    database_path: Path,
    *,
    task: str,
    workspace: Path,
    artifacts: Sequence[Artifact],
    tests_passed: bool | None,
) -> int:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(database_path) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS workflow_runs (
                id INTEGER PRIMARY KEY,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                workspace TEXT NOT NULL,
                task TEXT NOT NULL,
                tests_passed INTEGER
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS workflow_artifacts (
                workflow_id INTEGER NOT NULL REFERENCES workflow_runs(id)
                    ON DELETE CASCADE,
                sequence INTEGER NOT NULL,
                stage TEXT NOT NULL,
                content TEXT NOT NULL,
                PRIMARY KEY (workflow_id, sequence)
            )
            """
        )
        cursor = connection.execute(
            """
            INSERT INTO workflow_runs (workspace, task, tests_passed)
            VALUES (?, ?, ?)
            """,
            (
                str(workspace),
                task,
                None if tests_passed is None else int(tests_passed),
            ),
        )
        workflow_id = cursor.lastrowid
        if workflow_id is None:
            raise RuntimeError("Could not save the workflow run.")
        connection.executemany(
            """
            INSERT INTO workflow_artifacts
                (workflow_id, sequence, stage, content)
            VALUES (?, ?, ?, ?)
            """,
            [
                (workflow_id, index, artifact.stage, artifact.content)
                for index, artifact in enumerate(artifacts)
            ],
        )
    return workflow_id

