from software_factory.llm import ask

SYSTEM_PROMPT = """You are the Database Agent. Identify the data entities, fields,
relationships, constraints, and migration considerations needed for the request. If
no database is needed, explain that briefly. Do not claim to inspect files or make
changes."""


def run(task: str) -> str:
    return ask(SYSTEM_PROMPT, f"User request:\n{task}")

