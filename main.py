from __future__ import annotations

import argparse
from pathlib import Path

from software_factory.manager import run_workflow


def approve_execution(description: str) -> bool:
    print(f"\nApproval required:\n{description}")
    try:
        answer = input("Allow this test run? [y/N]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print("\nExecution denied.")
        return False
    return answer == "y"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Coordinate specialist AI agents through a software project."
    )
    parser.add_argument(
        "--workspace",
        type=Path,
        default=Path.cwd(),
        help="Project folder agents may inspect or edit (default: current folder).",
    )
    parser.add_argument(
        "--llm-documentation",
        action="store_true",
        help="Use an LLM to write documentation instead of the local template.",
    )
    parser.add_argument("task", nargs="*", help="The feature or project request.")
    args = parser.parse_args()

    task = " ".join(args.task).strip()
    if not task:
        task = input("What should the software factory build? ").strip()
    if not task:
        parser.error("A non-empty task is required.")

    workspace = args.workspace.resolve()
    if not workspace.is_dir():
        parser.error(f"Workspace folder does not exist: {workspace}")

    try:
        result = run_workflow(
            task,
            workspace_root=workspace,
            approval_callback=approve_execution,
            progress_callback=lambda stage: print(f"\n[{stage}]"),
            use_llm_documentation=args.llm_documentation,
        )
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"Software factory stopped: {error}\n")

    print(f"\n{result.final_summary}")


if __name__ == "__main__":
    main()

