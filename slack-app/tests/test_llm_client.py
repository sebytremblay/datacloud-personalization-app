"""Tests for the Gemini-backed LLM client."""

import os
from unittest.mock import patch, MagicMock

import pytest

from modules.llm_client import LLMClient


# ---------------------------------------------------------------------------
# Initialization
# ---------------------------------------------------------------------------

class TestLLMClientInit:
    def test_no_api_key_means_unavailable(self):
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("GOOGLE_API_KEY", None)
            client = LLMClient()
        assert client.available is False
        assert client.generate("sys", "hi") is None

    def test_placeholder_key_means_unavailable(self):
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "your-gemini-api-key"}):
            client = LLMClient()
        assert client.available is False

    @patch("modules.llm_client.genai")
    def test_valid_key_initialises_client(self, mock_genai):
        mock_genai.Client.return_value = MagicMock()
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "AIzaSyActualKey"}):
            client = LLMClient()
        assert client.available is True
        mock_genai.Client.assert_called_once_with(api_key="AIzaSyActualKey")


# ---------------------------------------------------------------------------
# generate
# ---------------------------------------------------------------------------

class TestGenerate:
    @patch("modules.llm_client.genai")
    def test_generate_returns_text(self, mock_genai):
        mock_resp = MagicMock()
        mock_resp.text = "Hello from Gemini"
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_resp
        mock_genai.Client.return_value = mock_client

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "AIzaSyTest"}):
            client = LLMClient()

        result = client.generate("You are helpful.", "Say hello", max_tokens=100)
        assert result == "Hello from Gemini"
        mock_client.models.generate_content.assert_called_once()

    @patch("modules.llm_client.genai")
    def test_generate_returns_none_on_error(self, mock_genai):
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = RuntimeError("API down")
        mock_genai.Client.return_value = mock_client

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "AIzaSyTest"}):
            client = LLMClient()

        assert client.generate("sys", "prompt") is None


# ---------------------------------------------------------------------------
# generate_with_context
# ---------------------------------------------------------------------------

class TestGenerateWithContext:
    @patch("modules.llm_client.genai")
    def test_prepends_data_context(self, mock_genai):
        mock_resp = MagicMock()
        mock_resp.text = "contextualized answer"
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_resp
        mock_genai.Client.return_value = mock_client

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "AIzaSyTest"}):
            client = LLMClient()

        client.generate_with_context("sys", "question", "some data")
        call_args = mock_client.models.generate_content.call_args
        contents = call_args.kwargs.get("contents", "")
        assert "<data_context>" in contents
        assert "some data" in contents

    @patch("modules.llm_client.genai")
    def test_empty_context_passes_prompt_unchanged(self, mock_genai):
        mock_resp = MagicMock()
        mock_resp.text = "answer"
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_resp
        mock_genai.Client.return_value = mock_client

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "AIzaSyTest"}):
            client = LLMClient()

        client.generate_with_context("sys", "question", "")
        call_args = mock_client.models.generate_content.call_args
        contents = call_args.kwargs.get("contents") or call_args[1].get("contents")
        assert contents == "question"


# ---------------------------------------------------------------------------
# generate_json
# ---------------------------------------------------------------------------

class TestGenerateJSON:
    @patch("modules.llm_client.genai")
    def test_extracts_json_object_from_text(self, mock_genai):
        mock_resp = MagicMock()
        mock_resp.text = 'Here is the result: {"name": "Test", "value": 42} hope that helps!'
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_resp
        mock_genai.Client.return_value = mock_client

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "AIzaSyTest"}):
            client = LLMClient()

        result = client.generate_json("sys", "give json")
        assert result == {"name": "Test", "value": 42}

    @patch("modules.llm_client.genai")
    def test_extracts_json_array_from_text(self, mock_genai):
        mock_resp = MagicMock()
        mock_resp.text = 'Sure: [{"id": 1}, {"id": 2}]'
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_resp
        mock_genai.Client.return_value = mock_client

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "AIzaSyTest"}):
            client = LLMClient()

        result = client.generate_json("sys", "give list")
        assert result == [{"id": 1}, {"id": 2}]

    @patch("modules.llm_client.genai")
    def test_returns_none_for_non_json(self, mock_genai):
        mock_resp = MagicMock()
        mock_resp.text = "No JSON here, just plain text."
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_resp
        mock_genai.Client.return_value = mock_client

        with patch.dict(os.environ, {"GOOGLE_API_KEY": "AIzaSyTest"}):
            client = LLMClient()

        assert client.generate_json("sys", "prompt") is None
