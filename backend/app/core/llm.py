import json
import logging
from collections.abc import AsyncIterator
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)


class LLMClient:
    """Unified LLM wrapper for Google Gemini (primary) with Groq fallback."""

    def __init__(self) -> None:
        self._gemini_client: Any = None
        self._groq_client: Any = None

    @property
    def has_gemini(self) -> bool:
        key = settings.gemini_api_key.strip()
        return bool(key and key != "your_gemini_api_key_here")

    @property
    def has_groq(self) -> bool:
        return bool(settings.groq_api_key.strip())

    @property
    def is_configured(self) -> bool:
        return self.has_gemini or self.has_groq

    def _get_gemini(self) -> Any:
        if self._gemini_client is None:
            from google import genai

            self._gemini_client = genai.Client(api_key=settings.gemini_api_key)
        return self._gemini_client

    def _get_groq(self) -> Any:
        if self._groq_client is None:
            from groq import AsyncGroq

            self._groq_client = AsyncGroq(api_key=settings.groq_api_key)
        return self._groq_client

    async def generate_text(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
    ) -> str:
        """Generate a complete text response using Gemini or Groq fallback."""
        if self.has_gemini:
            try:
                from google.genai import types

                client = self._get_gemini()
                response = await client.aio.models.generate_content(
                    model=settings.gemini_model,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        temperature=temperature,
                    ),
                )
                if response.text:
                    return response.text
            except Exception as exc:
                logger.warning("Gemini generation failed, trying fallback: %s", exc)
                if not self.has_groq:
                    raise

        if self.has_groq:
            client = self._get_groq()
            completion = await client.chat.completions.create(
                model=settings.groq_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
            )
            return completion.choices[0].message.content or ""

        raise RuntimeError(
            "No LLM API key configured. Set GEMINI_API_KEY or GROQ_API_KEY in .env."
        )

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        """Generate a JSON object response."""
        raw = await self.generate_text(
            system_prompt=system_prompt + "\nRespond ONLY with valid JSON.",
            user_prompt=user_prompt,
            temperature=temperature,
        )
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            cleaned = "\n".join(lines).strip()
        return json.loads(cleaned)

    async def stream_text(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
    ) -> AsyncIterator[str]:
        """Stream response tokens asynchronously."""
        if self.has_gemini:
            try:
                from google.genai import types

                client = self._get_gemini()
                stream = await client.aio.models.generate_content_stream(
                    model=settings.gemini_model,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        temperature=temperature,
                    ),
                )
                async for chunk in stream:
                    if chunk.text:
                        yield chunk.text
                return
            except Exception as exc:
                logger.warning("Gemini streaming failed, trying fallback: %s", exc)
                if not self.has_groq:
                    raise

        if self.has_groq:
            client = self._get_groq()
            stream = await client.chat.completions.create(
                model=settings.groq_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
                stream=True,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta
            return

        raise RuntimeError(
            "No LLM API key configured. Set GEMINI_API_KEY or GROQ_API_KEY in .env."
        )


llm_client = LLMClient()
