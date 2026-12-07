from __future__ import annotations

import json

from software_factory.llm import ask

SYSTEM_PROMPT = """You are the Project Analysis Agent. Analyze the request once and
return exactly one JSON object with string fields "requirements", "ui_design", and
"database_design". Requirements must be concise, testable acceptance criteria.
The UI and database fields should give useful designs only when the request needs
them; otherwise use the exact value "Not needed for this request." Do not claim to
inspect or modify project files. Do not include markdown fences or other text."""


def run(task: str, project_context: str) -> dict[str, str]:
    response = ask(
        SYSTEM_PROMPT,
        f"Request:\n{task}\n\nExisting project context:\n{project_context}",
    )
    try:
        analysis = json.loads(response)
    except json.JSONDecodeError as error:
        raise RuntimeError(
            "The Project Analysis Agent returned invalid JSON."
        ) from error
    expected_fields = {"requirements", "ui_design", "database_design"}
    if (
        not isinstance(analysis, dict)
        or set(analysis) != expected_fields
        or any(not isinstance(analysis[field], str) for field in expected_fields)
    ):
        raise RuntimeError(
            "The Project Analysis Agent must return string values for "
            "requirements, ui_design, and database_design."
        )
    return analysis
