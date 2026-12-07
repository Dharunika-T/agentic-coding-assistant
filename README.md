# Agentic Software Factory

A beginner-friendly Project 2 that coordinates specialist AI agents through a
software-development workflow. It builds on ideas from Project 1, but is a separate
project and repository.

## What happens when you give it a task?

```text
                         Project Manager
                               |
                               v
                    Project Analysis Agent
                               |
       +-----------------------+-----------------------+
       v                       v                       v
 Requirements             UI Design              Database Design
       +-----------------------+-----------------------+
                               v
                         Coding Agent
                               |
                 +-------------+-------------+
                 v                           v
           Testing Agent             Local Documentation
                 |
           Debug if needed
                 |
        Coding Agent fixes, then retest
                 |
                 v
          Project Manager
                 |
                 v
          Final project report
```

The Project Manager is ordinary Python orchestration code. It gathers a compact
local project summary and uses one Project Analysis Agent call to produce the
requirements, UI, and database artifacts. The Coding Agent receives those outputs.
Testing runs locally after approval, and routine documentation is generated from a
local template and project facts. If tests fail, the Debugging Agent explains the
failure and the Coding Agent gets a bounded chance to fix it.

## Understand the code

- `main.py` reads the task, workspace, and execution approval.
- `software_factory/manager.py` is the workflow coordinator. Read this first to see
  the order of agent handoffs.
- `software_factory/agents/` contains one small module per specialist role.
- `software_factory/tools/filesystem.py` contains the Coding Agent's workspace tools.
- `software_factory/tools/python_runner.py` runs the fixed pytest command only after
  approval.
- `software_factory/models.py` defines the small data objects passed between stages.

Each stage returns an artifact (a text result with a stage name). Later stages
receive the artifacts they need; they do not share hidden mutable state. Use
`--llm-documentation` to opt into narrative documentation from the LLM instead of
the default local template:

```powershell
python main.py --workspace "C:\path\to\your\project" --llm-documentation "Add a contact form"
```

## Setup

Use Python 3.10 or later:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set `GROQ_API_KEY` to your Groq API key. The example uses
`openai/gpt-oss-20b`; change `GROQ_MODEL` if you want another model available
to your Groq account. Keep `.env` private; it is ignored by Git. The default Groq
API base URL is `https://api.groq.com/openai/v1`.

## Run a task

Pass the folder the agents are allowed to work in:

```powershell
python main.py --workspace "C:\path\to\your\project" "Add a contact form"
```

If you omit the task, the app asks for one:

```powershell
python main.py --workspace "C:\path\to\your\project"
```

The Testing Agent can run the target project's pytest suite. Tests may execute
arbitrary Python code with your account's permissions, so inspect the approval prompt
and only approve code you trust. This approval is not a security sandbox.

The documentation stage produces a `docs/PROJECT_GUIDE.md` file if that path does not
already exist. If it exists, the draft is included in the final report instead of
overwriting your file.

Workflow runs and their stage artifacts are saved locally in
`data/workflows.db` inside this Project 2 checkout. This database is ignored by Git.
It can contain the task and generated project details, so do not enter credentials or
other secrets in a request.

Identical prompt-only LLM requests can optionally be cached in
`data/llm_cache.db` for seven days. Set `LLM_CACHE_ENABLED=true` in `.env` to enable
it, or `LLM_CACHE_ENABLED=false` to leave it off (the default). Set
`LLM_CACHE_PATH` to choose another cache file. Only prompt-only requests use this
cache; the Coding Agent's changing tool-call rounds do not. Caching can avoid repeat
requests and reduce cost or latency, but it does not reduce the tokens in a request
that still needs to be sent.

## Run this project's tests

```powershell
python -m pytest -q
```

The workflow tests mock the model and execution tools; they do not require API keys.

## Current boundaries

- The Project Analysis Agent generates Requirements, UI design, and Database design
  artifacts in one request; UI/database sections can be marked not needed.
- Routine project documentation uses a local template; use `--llm-documentation`
  when narrative generation is needed.
- The Coding Agent can read, search, create, and make one exact text replacement in
  workspace files. It cannot run arbitrary shell commands.
- The Coding Agent can also run approved Python or pytest commands and approved Ruff/mypy
  checks. Changed Python files have a bounded automatic check-and-fix cycle.
- Workspace facts and the latest bounded conversation summaries are stored in
  `memory/project_memory.db` inside the target workspace. Secret-like content is rejected.
- The Testing Agent runs only `python -m pytest -q`, after approval.
- Debugging is limited to two fix-and-retest attempts per workflow.
- LLM output and passing tests do not guarantee that generated code is correct or
  secure. Review changes before using them.

