import os
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from software_factory.llm import ask, chat


def test_chat_uses_groq_configuration() -> None:
    completion = object()
    with (
        patch("software_factory.llm.OpenAI") as client,
        patch.dict(
            os.environ,
            {
                "GROQ_API_KEY": "test-key",
                "GROQ_MODEL": "openai/gpt-oss-20b",
            },
            clear=True,
        ),
    ):
        client.return_value.__enter__.return_value.chat.completions.create.return_value = (
            completion
        )
        result = chat([{"role": "user", "content": "hello"}])

    assert result is completion
    client.assert_called_once_with(
        api_key="test-key",
        base_url="https://api.groq.com/openai/v1",
        timeout=30,
        max_retries=0,
    )


def test_chat_requires_groq_credentials() -> None:
    with patch.dict(os.environ, {}, clear=True), pytest.raises(
        RuntimeError, match="GROQ_API_KEY and GROQ_MODEL"
    ):
        chat([{"role": "user", "content": "hello"}])


def test_ask_caches_identical_prompt_only_requests(tmp_path) -> None:
    environment = {
        "GROQ_API_KEY": "test-key",
        "GROQ_MODEL": "test-model",
        "LLM_CACHE_ENABLED": "true",
        "LLM_CACHE_PATH": str(tmp_path / "llm-cache.db"),
    }
    completion = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="cached result"))]
    )
    with (
        patch.dict(os.environ, environment, clear=True),
        patch("software_factory.llm.chat", return_value=completion) as llm_chat,
    ):
        assert ask("system", "prompt") == "cached result"
        assert ask("system", "prompt") == "cached result"

    llm_chat.assert_called_once()


def test_ask_cache_key_separates_distinct_prompts(tmp_path) -> None:
    environment = {
        "GROQ_API_KEY": "test-key",
        "GROQ_MODEL": "test-model",
        "LLM_CACHE_ENABLED": "true",
        "LLM_CACHE_PATH": str(tmp_path / "llm-cache.db"),
    }
    completions = [
        SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=response))]
        )
        for response in ("first", "second")
    ]
    with (
        patch.dict(os.environ, environment, clear=True),
        patch("software_factory.llm.chat", side_effect=completions) as llm_chat,
    ):
        assert ask("system", "first prompt") == "first"
        assert ask("system", "second prompt") == "second"

    assert llm_chat.call_count == 2


def test_ask_cache_key_separates_models(tmp_path) -> None:
    environment = {
        "GROQ_API_KEY": "test-key",
        "GROQ_MODEL": "first-model",
        "LLM_CACHE_ENABLED": "true",
        "LLM_CACHE_PATH": str(tmp_path / "llm-cache.db"),
    }
    completions = [
        SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=response))]
        )
        for response in ("first", "second")
    ]
    with (
        patch.dict(os.environ, environment, clear=True),
        patch("software_factory.llm.chat", side_effect=completions) as llm_chat,
    ):
        assert ask("system", "prompt") == "first"
        os.environ["GROQ_MODEL"] = "second-model"
        assert ask("system", "prompt") == "second"

    assert llm_chat.call_count == 2


def test_ask_does_not_cache_when_disabled(tmp_path) -> None:
    environment = {
        "GROQ_API_KEY": "test-key",
        "GROQ_MODEL": "test-model",
        "LLM_CACHE_ENABLED": "false",
        "LLM_CACHE_PATH": str(tmp_path / "llm-cache.db"),
    }
    completion = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="response"))]
    )
    with (
        patch.dict(os.environ, environment, clear=True),
        patch("software_factory.llm.chat", return_value=completion) as llm_chat,
    ):
        ask("system", "prompt")
        ask("system", "prompt")

    assert llm_chat.call_count == 2
