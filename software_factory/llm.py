from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from openai import APIError, OpenAI

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def chat(
    messages: Sequence[dict[str, Any]],
    *,
    tools: list[dict[str, Any]] | None = None,
) -> Any:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    model = os.getenv("OPENAI_MODEL", "").strip()
    if not api_key or not model:
        raise RuntimeError(
            "Set OPENAI_API_KEY and OPENAI_MODEL in the Project 2 .env file."
        )

    base_url = os.getenv("OPENAI_BASE_URL", "").strip() or None
    request: dict[str, Any] = {
        "model": model,
        "messages": list(messages),
        "temperature": 0.2,
    }
    if tools is not None:
        request["tools"] = tools

    try:
        with OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=30,
            max_retries=0,
        ) as client:
            return client.chat.completions.create(**request)
    except APIError as error:
        raise RuntimeError(
            f"The configured LLM request failed ({type(error).__name__}). "
            "Check the provider, API key, model, and network connection."
        ) from error


def ask(system_prompt: str, user_prompt: str) -> str:
    completion = chat(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
    )
    if not completion.choices:
        raise RuntimeError("The LLM returned no response choices.")
    content = completion.choices[0].message.content
    if not content:
        raise RuntimeError("The LLM returned an empty response.")
    return content

