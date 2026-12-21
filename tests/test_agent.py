import os
import unittest
from unittest.mock import patch

import pandas as pd

from agent import build_agent
from langchain.agents.structured_output import ToolStrategy

from schemas import CSVAnalysisResponse


class AgentConfigurationTests(unittest.TestCase):
    def test_local_ollama_disables_thinking_and_passes_only_column_names(self):
        environment = {
            "OPENAI_API_KEY": "ollama",
            "OPENAI_MODEL": "qwen3:8b",
            "OPENAI_BASE_URL": "http://localhost:11434/v1",
        }
        dataframe = pd.DataFrame({"rating": [2.5]})
        with (
            patch.dict(os.environ, environment, clear=True),
            patch("agent.ChatOpenAI") as chat_model,
            patch("agent.create_agent") as create_agent,
        ):
            build_agent(dataframe)

        self.assertEqual(
            chat_model.call_args.kwargs["reasoning_effort"],
            "none",
        )
        prompt = create_agent.call_args.kwargs["system_prompt"]
        response_format = create_agent.call_args.kwargs["response_format"]
        self.assertIn("You are the CSV Analysis Agent.", prompt)
        self.assertIn('"rating"', prompt)
        self.assertNotIn("2.5", prompt)
        self.assertIsInstance(response_format, ToolStrategy)
        self.assertIs(response_format.schema, CSVAnalysisResponse)

    def test_structured_response_validates_supported_statuses(self):
        response = CSVAnalysisResponse(
            status="insufficient_data",
            answer="The CSV has no rating column.",
        )
        self.assertEqual(response.status, "insufficient_data")
        with self.assertRaises(ValueError):
            CSVAnalysisResponse(status="maybe", answer="Unvalidated status.")

    def test_non_ollama_provider_keeps_default_reasoning_setting(self):
        environment = {
            "MODEL_PROVIDER": "openai",
            "OPENAI_API_KEY": "test-key",
            "OPENAI_MODEL": "test-model",
            "OPENAI_BASE_URL": "http://localhost:11434/v1",
        }
        with (
            patch.dict(os.environ, environment, clear=True),
            patch("agent.ChatOpenAI") as chat_model,
            patch("agent.create_agent"),
        ):
            build_agent(pd.DataFrame({"rating": [2.5]}))

        self.assertEqual(
            chat_model.call_args.kwargs["base_url"],
            "https://api.openai.com/v1",
        )
        self.assertNotIn("reasoning_effort", chat_model.call_args.kwargs)

    def test_openai_mode_requires_a_real_api_key(self):
        environment = {
            "MODEL_PROVIDER": "openai",
            "OPENAI_API_KEY": "ollama",
            "OPENAI_MODEL": "test-model",
            "OPENAI_BASE_URL": "http://localhost:11434/v1",
        }
        with patch.dict(os.environ, environment, clear=True):
            with self.assertRaisesRegex(
                RuntimeError,
                "Set OPENAI_API_KEY to your OpenAI API key",
            ):
                build_agent(pd.DataFrame({"rating": [2.5]}))

    def test_ollama_mode_defaults_to_local_endpoint_and_placeholder_key(self):
        environment = {
            "MODEL_PROVIDER": "ollama",
            "OPENAI_MODEL": "qwen3:8b",
        }
        with (
            patch.dict(os.environ, environment, clear=True),
            patch("agent.ChatOpenAI") as chat_model,
            patch("agent.create_agent"),
        ):
            build_agent(pd.DataFrame({"rating": [2.5]}))

        self.assertEqual(chat_model.call_args.kwargs["api_key"], "ollama")
        self.assertEqual(
            chat_model.call_args.kwargs["base_url"],
            "http://localhost:11434/v1",
        )


if __name__ == "__main__":
    unittest.main()
