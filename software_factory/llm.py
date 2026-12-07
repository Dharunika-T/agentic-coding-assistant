from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from openai import APIError, OpenAI

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

DEFAULT_CACHE_PATH = Path(__file__).resolve().parents[1] / "data" / "llm_cache.db"
CACHE_TTL_SECONDS = 7 * 24 * 60 * 60


def _provider_config() -> tuple[str, str, str]:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    model = os.getenv("GROQ_MODEL", "").strip()
    if not api_key or not model:
        raise RuntimeError(
            "Set GROQ_API_KEY and GROQ_MODEL in the Project 2 .env file."
        )
    base_url = (
        os.getenv("GROQ_BASE_URL", "").strip()
        or "https://api.groq.com/openai/v1"
    )
    return api_key, model, base_url


def _cache_enabled() -> bool:
    value = os.getenv("LLM_CACHE_ENABLED", "false").strip().lower()
    if value in {"1", "true", "yes"}:
        return True
    if value in {"0", "false", "no", ""}:
        return False
    raise RuntimeError("LLM_CACHE_ENABLED must be true or false.")


def _cache_path() -> Path:
    configured_path = os.getenv("LLM_CACHE_PATH", "").strip()
    return Path(configured_path) if configured_path else DEFAULT_CACHE_PATH


def _cache_key(
    model: str, base_url: str, system_prompt: str, user_prompt: str
) -> str:
    identity = json.dumps(
        {
            "model": model,
            "base_url": base_url,
            "temperature": 0.2,
            "system_prompt": system_prompt,
            "user_prompt": user_prompt,
        },
        sort_keys=True,
    )
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def _read_cached_response(cache_key: str) -> str | None:
    database_path = _cache_path()
    database_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS llm_responses (
                cache_key TEXT PRIMARY KEY,
                response TEXT NOT NULL,
                created_at INTEGER NOT NULL
            )
            """
        )
        now = int(time.time())
        connection.execute(
            "DELETE FROM llm_responses WHERE created_at < ?",
            (now - CACHE_TTL_SECONDS,),
        )
        row = connection.execute(
            "SELECT response FROM llm_responses "
            "WHERE cache_key = ? AND created_at >= ?",
            (cache_key, now - CACHE_TTL_SECONDS),
        ).fetchone()
    return row[0] if row is not None else None


def _write_cached_response(cache_key: str, response: str) -> None:
    database_path = _cache_path()
    database_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS llm_responses (
                cache_key TEXT PRIMARY KEY,
                response TEXT NOT NULL,
                created_at INTEGER NOT NULL
            )
            """
        )
        connection.execute(
            """
            INSERT INTO llm_responses (cache_key, response, created_at)
            VALUES (?, ?, ?)
            ON CONFLICT(cache_key) DO UPDATE SET
                response = excluded.response,
                created_at = excluded.created_at
            """,
            (cache_key, response, int(time.time())),
        )


def chat(
    messages: Sequence[dict[str, Any]],
    *,
    tools: list[dict[str, Any]] | None = None,
) -> Any:
    api_key, model, base_url = _provider_config()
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
            f"Provider detail: {error}. "
            "Check the provider, API key, model, and network connection."
        ) from error


def ask(system_prompt: str, user_prompt: str) -> str:
    _, model, base_url = _provider_config()
    cache_key = _cache_key(model, base_url, system_prompt, user_prompt)
    cache_enabled = _cache_enabled()
    if cache_enabled:
        cached_response = _read_cached_response(cache_key)
        if cached_response is not None:
            return cached_response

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
    if cache_enabled:
        _write_cached_response(cache_key, content)
    return content

