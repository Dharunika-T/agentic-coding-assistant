from __future__ import annotations

import os
from pathlib import Path
from typing import Any

MAX_FILE_BYTES = 200_000
MAX_SEARCH_RESULTS = 40
IGNORED_DIRECTORIES = {
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "__pycache__",
    "venv",
}
SENSITIVE_SUFFIXES = {".key", ".pem", ".p12", ".pfx"}

FILESYSTEM_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List project files, excluding secrets and caches.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read one UTF-8 project file.",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_files",
            "description": "Search project filenames and UTF-8 file contents.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "file_pattern": {"type": "string"},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_file",
            "description": "Create a new project file without overwriting an existing file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["path", "content"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "Replace one exact, unique text occurrence in a file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "old_text": {"type": "string"},
                    "new_text": {"type": "string"},
                },
                "required": ["path", "old_text", "new_text"],
                "additionalProperties": False,
            },
        },
    },
]


def resolve_path(workspace_root: Path, relative_path: str) -> Path:
    if not relative_path or "\x00" in relative_path:
        raise ValueError("A valid relative project path is required.")
    root = workspace_root.resolve()
    target = (root / relative_path).resolve()
    try:
        target.relative_to(root)
    except ValueError as error:
        raise ValueError("Path must stay inside the project workspace.") from error

    relative_parts = target.relative_to(root).parts
    if any(part.lower() in IGNORED_DIRECTORIES for part in relative_parts):
        raise ValueError("Access to internal, virtual-environment, or cache paths is denied.")
    if any(
        part.lower() == ".env" or part.lower().startswith(".env.")
        for part in relative_parts
    ):
        raise ValueError("Access to environment and secret files is denied.")
    if target.suffix.lower() in SENSITIVE_SUFFIXES:
        raise ValueError("Access to private-key files is denied.")
    return target


def _is_ignored(path: Path, root: Path) -> bool:
    try:
        relative = path.relative_to(root)
    except ValueError:
        return True
    if any(part.lower() in IGNORED_DIRECTORIES for part in relative.parts):
        return True
    if any(
        part.lower() == ".env" or part.lower().startswith(".env.")
        for part in relative.parts
    ):
        return True
    return path.suffix.lower() in SENSITIVE_SUFFIXES


def list_files(workspace_root: Path) -> str:
    root = workspace_root.resolve()
    entries: list[str] = []
    for current, directories, files in os.walk(root, topdown=True, followlinks=False):
        current_path = Path(current)
        directories[:] = [
            name
            for name in directories
            if not _is_ignored(current_path / name, root)
            and not (current_path / name).is_symlink()
        ]
        for name in files:
            path = current_path / name
            if not path.is_symlink() and not _is_ignored(path, root):
                entries.append(path.relative_to(root).as_posix())
                if len(entries) >= 300:
                    return "\n".join(entries) + "\n[Listing limited to 300 files.]"
    return "\n".join(entries) if entries else "No project files found."


def read_file(workspace_root: Path, path: str) -> str:
    target = resolve_path(workspace_root, path)
    if not target.is_file():
        raise FileNotFoundError(f"File does not exist: {path}")
    if target.stat().st_size > MAX_FILE_BYTES:
        raise ValueError(f"File exceeds the {MAX_FILE_BYTES}-byte read limit.")
    return target.read_text(encoding="utf-8")


def search_files(
    workspace_root: Path, query: str, file_pattern: str = "*"
) -> str:
    if not query.strip():
        raise ValueError("Search query cannot be empty.")
    root = workspace_root.resolve()
    matches: list[str] = []
    for current, directories, files in os.walk(root, topdown=True, followlinks=False):
        current_path = Path(current)
        directories[:] = [
            name
            for name in directories
            if not _is_ignored(current_path / name, root)
            and not (current_path / name).is_symlink()
        ]
        for name in files:
            path = current_path / name
            if (
                path.is_symlink()
                or _is_ignored(path, root)
                or path.stat().st_size > MAX_FILE_BYTES
            ):
                continue
            relative = path.relative_to(root).as_posix()
            if file_pattern not in {"", "*"} and not (
                path.match(file_pattern) or Path(relative).match(file_pattern)
            ):
                continue
            if query.casefold() in relative.casefold():
                matches.append(f"{relative}: [path match]")
            try:
                for line_number, line in enumerate(
                    path.read_text(encoding="utf-8").splitlines(), start=1
                ):
                    if query.casefold() in line.casefold():
                        matches.append(
                            f"{relative}:{line_number}: {line.strip()[:200]}"
                        )
                        if len(matches) >= MAX_SEARCH_RESULTS:
                            return "\n".join(matches) + "\n[Search limit reached.]"
            except UnicodeDecodeError:
                continue
    return "\n".join(matches) if matches else "No matching files or text found."


def create_file(workspace_root: Path, path: str, content: str) -> str:
    target = resolve_path(workspace_root, path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8", newline="") as file:
        file.write(content)
    return f"Created {target.relative_to(workspace_root.resolve()).as_posix()}."


def edit_file(
    workspace_root: Path, path: str, old_text: str, new_text: str
) -> str:
    if not old_text:
        raise ValueError("old_text cannot be empty.")
    target = resolve_path(workspace_root, path)
    if not target.is_file():
        raise FileNotFoundError(f"File does not exist: {path}")
    if target.stat().st_size > MAX_FILE_BYTES:
        raise ValueError(f"File exceeds the {MAX_FILE_BYTES}-byte edit limit.")
    content = target.read_text(encoding="utf-8")
    occurrences = content.count(old_text)
    if occurrences != 1:
        raise ValueError(
            f"Expected old_text to occur exactly once; found {occurrences} matches."
        )
    target.write_text(content.replace(old_text, new_text, 1), encoding="utf-8")
    return f"Edited {target.relative_to(workspace_root.resolve()).as_posix()}."


def execute_tool(
    name: str, arguments: dict[str, object], workspace_root: Path
) -> str:
    try:
        if name == "list_files" and not arguments:
            return list_files(workspace_root)
        if name == "read_file" and set(arguments) == {"path"}:
            path = arguments["path"]
            if isinstance(path, str):
                return read_file(workspace_root, path)
        if name == "search_files" and set(arguments).issubset(
            {"query", "file_pattern"}
        ):
            query = arguments.get("query")
            pattern = arguments.get("file_pattern", "*")
            if isinstance(query, str) and isinstance(pattern, str):
                return search_files(workspace_root, query, pattern)
        if name == "create_file" and set(arguments) == {"path", "content"}:
            path, content = arguments["path"], arguments["content"]
            if isinstance(path, str) and isinstance(content, str):
                return create_file(workspace_root, path, content)
        if name == "edit_file" and set(arguments) == {
            "path",
            "old_text",
            "new_text",
        }:
            path = arguments["path"]
            old_text = arguments["old_text"]
            new_text = arguments["new_text"]
            if (
                isinstance(path, str)
                and isinstance(old_text, str)
                and isinstance(new_text, str)
            ):
                return edit_file(workspace_root, path, old_text, new_text)
    except (OSError, UnicodeError, ValueError) as error:
        return f"Tool error: {error}"
    return f"Tool error: invalid arguments for {name!r}."

