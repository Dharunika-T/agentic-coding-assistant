from software_factory.llm import ask

SYSTEM_PROMPT = """You are the Requirement Agent. Convert the request into clear,
testable acceptance criteria. Separate must-have behavior from assumptions. Do not
claim to inspect files or make changes. Keep the output concise."""


def run(task: str) -> str:
    return ask(SYSTEM_PROMPT, f"User request:\n{task}")

