from software_factory.llm import ask

SYSTEM_PROMPT = """You are the Debugging Agent. Analyze the actual test output and
identify the most likely cause and a focused correction. Distinguish evidence from
guesses. Do not claim to edit files or rerun tests."""


def run(task: str, test_output: str) -> str:
    return ask(
        SYSTEM_PROMPT,
        f"Original request:\n{task}\n\nActual test result:\n{test_output}",
    )

