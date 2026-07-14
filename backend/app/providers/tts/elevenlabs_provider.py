"""
ElevenLabs TTS Provider implementation.

Uses the ElevenLabs streaming API for high-quality, low-latency
text-to-speech synthesis.
"""

import logging
from typing import AsyncGenerator

import httpx

from ..base import TTSProvider

logger = logging.getLogger(__name__)

ELEVENLABS_API_BASE = "https://api.elevenlabs.io/v1"


class ElevenLabsTTSProvider(TTSProvider):
    """
    TTS provider using ElevenLabs' streaming synthesis API.
    
    Produces high-quality, natural-sounding speech with low latency
    via chunked streaming.
    """

    def __init__(
        self,
        api_key: str,
        voice_id: str = "21m00Tcm4TlvDq8ikWAM",  # Rachel
        model: str = "eleven_monolingual_v1",
    ):
        self._api_key = api_key
        self._voice_id = voice_id
        self._model = model

    @property
    def name(self) -> str:
        return "elevenlabs"

    @property
    def display_name(self) -> str:
        return "ElevenLabs"

    @property
    def supports_emotion_tags(self) -> bool:
        # ElevenLabs natively renders inline tags like [excited], [happy],
        # [giggles], [whispers] as expressive speech, so the orchestrator
        # passes the tagged text through unchanged.
        return True

    @property
    def voice_id(self) -> str:
        return self._voice_id

    @voice_id.setter
    def voice_id(self, value: str):
        self._voice_id = value

    async def synthesize_speech(
        self,
        text: str,
        voice: str | None = None,
    ) -> AsyncGenerator[bytes, None]:
        """Stream audio from ElevenLabs TTS API."""
        voice_id = voice or self._voice_id
        url = f"{ELEVENLABS_API_BASE}/text-to-speech/{voice_id}/stream"

        headers = {
            "xi-api-key": self._api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        }

        payload = {
            "text": text,
            "model_id": self._model,
            "voice_settings": {
                "stability": 0.5,
                "similarity_boost": 0.75,
            },
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                async with client.stream("POST", url, json=payload, headers=headers) as response:
                    if response.status_code != 200:
                        error_text = await response.aread()
                        logger.error(f"ElevenLabs API error ({response.status_code}): {error_text}")
                        return
                    async for chunk in response.aiter_bytes(chunk_size=1024):
                        if chunk:
                            yield chunk
        except Exception as e:
            logger.error(f"ElevenLabs TTS error: {e}")

    async def is_available(self) -> bool:
        """Check if ElevenLabs API is reachable."""
        if not self._api_key:
            return False
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    f"{ELEVENLABS_API_BASE}/voices",
                    headers={"xi-api-key": self._api_key},
                )
                return response.status_code == 200
        except Exception:
            return False

    async def get_available_voices(self) -> list[dict]:
        """Fetch available voices from ElevenLabs."""
        if not self._api_key:
            return []
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    f"{ELEVENLABS_API_BASE}/voices",
                    headers={"xi-api-key": self._api_key},
                )
                if response.status_code == 200:
                    data = response.json()
                    return [
                        {"id": v["voice_id"], "name": v["name"]}
                        for v in data.get("voices", [])
                    ]
        except Exception as e:
            logger.error(f"Error fetching ElevenLabs voices: {e}")
        return []
