from __future__ import annotations

from pathlib import Path

from software_factory.tools.filesystem import list_files

MAX_CONTEXT_FILES = 40
KEY_PROJECT_FILES = {
    "README.md",
    "pyproject.toml",
    "requirements.txt",
    "package.json",
    "Cargo.toml",
    "go.mod",
    "pom.xml",
    "build.gradle",
}


def summarize_project(workspace_root: Path) -> str:
    listing = list_files(workspace_root)
    if listing == "No project files found.":
        return listing

    files = listing.splitlines()
    listing_truncated = files[-1].startswith("[Listing limited to ")
    project_files = files[:-1] if listing_truncated else files
    visible_files = project_files[:MAX_CONTEXT_FILES]
    key_files = [path for path in project_files if path in KEY_PROJECT_FILES]
    count_description = (
        f"at least {len(project_files)} listed files"
        if listing_truncated
        else f"{len(project_files)} listed files"
    )
    lines = [f"Project contains {count_description}."]
    if key_files:
        lines.append(f"Project manifests/docs: {', '.join(key_files)}.")
    lines.append("Project file paths:")
    lines.extend(f"- {path}" for path in visible_files)
    if len(project_files) > MAX_CONTEXT_FILES:
        lines.append(
            f"- [Omitted at least {len(project_files) - MAX_CONTEXT_FILES} additional paths]"
            if listing_truncated
            else f"- [Omitted {len(project_files) - MAX_CONTEXT_FILES} additional paths]"
        )
    return "\n".join(lines)
