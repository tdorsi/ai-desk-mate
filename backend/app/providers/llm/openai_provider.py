"""
OpenAI LLM Provider implementation.

This provider supports the OpenAI Chat Completions API and any
OpenAI-compatible endpoint (e.g., llama.cpp server, Ollama, LM Studio).
By changing the base_url, you can point this provider at a local server.
"""

import logging
from typing import AsyncGenerator

from openai import AsyncOpenAI

from ..base import LLMProvider

logger = logging.getLogger(__name__)


class OpenAILLMProvider(LLMProvider):
    """
    LLM provider using OpenAI's Chat Completions API.
    
    Compatible with any OpenAI-compatible endpoint, including:
    - OpenAI API (api.openai.com)
    - llama.cpp server (localhost:8080)
    - Ollama (localhost:11434)
    - LM Studio
    """

    def __init__(self, api_key: str, base_url: str = "https://api.openai.com/v1", model: str = "gpt-4o-mini"):
        # The OpenAI SDK requires a non-empty api_key even for local
        # OpenAI-compatible servers (e.g. llama.cpp) that ignore it. Fall back to
        # a harmless placeholder so a keyless local endpoint still works.
        self._api_key = api_key or "sk-no-key-required"
        self._base_url = base_url
        self._model = model
        self._client = AsyncOpenAI(
            api_key=self._api_key,
            base_url=base_url,
        )

    @property
    def name(self) -> str:
        return "openai"

    @property
    def display_name(self) -> str:
        return "OpenAI (GPT)"

    @property
    def model(self) -> str:
        return self._model

    @model.setter
    def model(self, value: str):
        self._model = value

    async def generate_response(
        self,
        messages: list[dict],
        temperature: float = 0.8,
        max_tokens: int = 1024,
        stream: bool = True,
    ) -> AsyncGenerator[str, None]:
        """Generate a streaming response from OpenAI."""
        try:
            if stream:
                response = await self._client.chat.completions.create(
                    model=self._model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    stream=True,
                )
                async for chunk in response:
                    if chunk.choices and chunk.choices[0].delta.content:
                        yield chunk.choices[0].delta.content
            else:
                response = await self._client.chat.completions.create(
                    model=self._model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    stream=False,
                )
                if response.choices:
                    yield response.choices[0].message.content or ""
        except Exception as e:
            logger.error(f"OpenAI LLM error: {e}")
            yield f"[Error: {str(e)}]"

    async def is_available(self) -> bool:
        """Check if the OpenAI API is reachable."""
        try:
            # Simple models list call to verify connectivity
            await self._client.models.list()
            return True
        except Exception as e:
            logger.warning(f"OpenAI provider not available: {e}")
            return False
