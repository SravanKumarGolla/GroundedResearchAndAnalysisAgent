"""LangGraph-based agent configuration for CSV analysis."""

from __future__ import annotations

import os
from urllib.parse import urlsplit

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.structured_output import ToolStrategy
from langchain_openai import ChatOpenAI
from pandas import DataFrame

from prompts import build_system_prompt
from schemas import CSVAnalysisResponse
from tools import MAX_PROFILE_COLUMNS, MAX_VALUE_LENGTH, build_analysis_tools

MAX_TOOL_CALLS = 6
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434/v1"
OPENAI_BASE_URL = "https://api.openai.com/v1"


class ConfigurationError(RuntimeError):
    """Raised when required model configuration is missing."""


def _is_local_ollama_url(base_url: str | None) -> bool:
    if not base_url:
        return False
    try:
        parsed_url = urlsplit(base_url.strip())
        return (
            parsed_url.scheme in {"http", "https"}
            and parsed_url.hostname in {"localhost", "127.0.0.1", "::1"}
            and parsed_url.port == 11434
        )
    except ValueError:
        return False


def _get_model_configuration() -> tuple[str, str, str, str]:
    """Resolve provider, credentials, model name, and endpoint."""
    load_dotenv()
    model_name = os.getenv("OPENAI_MODEL", "").strip()
    configured_base_url = (
        os.getenv("OPENAI_BASE_URL") or os.getenv("OPENAI_API_BASE")
    )
    default_provider = (
        "ollama" if _is_local_ollama_url(configured_base_url) else "openai"
    )
    provider = os.getenv("MODEL_PROVIDER", default_provider).strip().lower()

    if provider not in {"ollama", "openai"}:
        raise ConfigurationError("MODEL_PROVIDER must be either 'ollama' or 'openai'.")
    if not model_name:
        raise ConfigurationError("OPENAI_MODEL is not configured.")

    if provider == "ollama":
        base_url = configured_base_url or DEFAULT_OLLAMA_BASE_URL
        if not _is_local_ollama_url(base_url):
            raise ConfigurationError(
                "Ollama mode requires OPENAI_BASE_URL to use localhost on port 11434."
            )
        api_key = os.getenv("OPENAI_API_KEY", "").strip() or "ollama"
        return provider, api_key, model_name, base_url

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key or api_key == "ollama":
        raise ConfigurationError(
            "Set OPENAI_API_KEY to your OpenAI API key when MODEL_PROVIDER=openai."
        )
    return provider, api_key, model_name, OPENAI_BASE_URL


def build_agent(dataframe: DataFrame):
    """Create an agent scoped to this uploaded dataset."""
    provider, api_key, model_name, base_url = _get_model_configuration()
    model_options = {
        "model": model_name,
        "api_key": api_key,
        "base_url": base_url,
        "use_responses_api": True,
        "model_kwargs": {"parallel_tool_calls": False},
        "temperature": 0,
    }
    if provider == "ollama":
        model_options["reasoning_effort"] = "none"
    model = ChatOpenAI(**model_options)
    column_names = [
        str(column)[:MAX_VALUE_LENGTH]
        for column in dataframe.columns[:MAX_PROFILE_COLUMNS]
    ]
    return create_agent(
        model=model,
        tools=build_analysis_tools(dataframe, max_tool_calls=MAX_TOOL_CALLS),
        system_prompt=build_system_prompt(
            column_names,
            omitted_column_count=max(
                0, len(dataframe.columns) - MAX_PROFILE_COLUMNS
            ),
        ),
        response_format=ToolStrategy(CSVAnalysisResponse),
    )
