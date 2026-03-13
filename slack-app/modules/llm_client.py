"""
LLM Client — wraps the Google Gemini API for all agent intelligence.
Every call has a fallback so the app works even when the API key is missing
or the request fails.
"""

from __future__ import annotations

import json
import logging
import os
import time

from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")


class LLMClient:
    def __init__(self):
        api_key = os.environ.get("GOOGLE_API_KEY")
        self.client = None
        if api_key and not api_key.startswith("your-"):
            try:
                self.client = genai.Client(api_key=api_key)
                logger.info("LLM client initialised (model=%s)", MODEL)
            except Exception as e:
                logger.warning("Failed to initialise Gemini client: %s", e)

    @property
    def available(self) -> bool:
        return self.client is not None

    def generate(self, system_prompt: str, user_prompt: str, max_tokens: int = 2048) -> str | None:
        if not self.client:
            return None
        try:
            logger.info("LLM request", extra={"model": MODEL, "max_tokens": max_tokens, "prompt_len": len(user_prompt)})
            start = time.perf_counter()
            resp = self.client.models.generate_content(
                model=MODEL,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    max_output_tokens=max_tokens,
                    thinking_config=types.ThinkingConfig(thinking_budget=0),
                ),
            )
            end = time.perf_counter()
            result = resp.text
            logger.info("LLM response", extra={"model": MODEL, "duration_ms": round((end - start) * 1000), "response_len": len(result)})
            return result
        except Exception as e:
            logger.exception("LLM generate error: %s", e)
            return None

    def generate_with_context(
        self,
        system_prompt: str,
        user_prompt: str,
        data_context: str,
        max_tokens: int = 2048,
    ) -> str | None:
        """Generate with Data Cloud grounding data prepended to the user prompt."""
        if data_context:
            enriched_prompt = (
                f"<data_context>\n{data_context}\n</data_context>\n\n{user_prompt}"
            )
        else:
            enriched_prompt = user_prompt
        return self.generate(system_prompt, enriched_prompt, max_tokens)

    def generate_json(self, system_prompt: str, user_prompt: str, max_tokens: int = 2048) -> dict | list | None:
        text = self.generate(system_prompt, user_prompt, max_tokens)
        if not text:
            return None
        try:
            obj_start, obj_end = text.find("{"), text.rfind("}") + 1
            arr_start, arr_end = text.find("["), text.rfind("]") + 1
            if obj_start >= 0 and obj_end > obj_start and (arr_start < 0 or obj_start <= arr_start):
                return json.loads(text[obj_start:obj_end])
            if arr_start >= 0 and arr_end > arr_start:
                return json.loads(text[arr_start:arr_end])
        except json.JSONDecodeError:
            logger.warning("LLM returned non-JSON: %.200s", text, extra={"raw_len": len(text)})
        return None

    def generate_json_with_context(
        self,
        system_prompt: str,
        user_prompt: str,
        data_context: str,
        max_tokens: int = 2048,
    ) -> dict | list | None:
        """generate_json but with Data Cloud grounding context."""
        if data_context:
            enriched_prompt = (
                f"<data_context>\n{data_context}\n</data_context>\n\n{user_prompt}"
            )
        else:
            enriched_prompt = user_prompt
        return self.generate_json(system_prompt, enriched_prompt, max_tokens)
