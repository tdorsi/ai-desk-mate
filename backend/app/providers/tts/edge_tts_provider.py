"""
Edge TTS Provider implementation.

Uses Microsoft Edge's free TTS service as a lightweight fallback option.
No API key required, making it ideal for development and testing.
"""

import io
import logging
from typing import AsyncGenerator

import edge_tts

from ..base import TTSProvider

logger = logging.getLogger(__name__)

# Popular Edge TTS voices
EDGE_TTS_VOICES = [
    {"id": "en-US-AvaNeural", "name": "Ava (US Female)"},
    {"id": "en-US-AndrewNeural", "name": "Andrew (US Male)"},
    {"id": "en-US-EmmaNeural", "name": "Emma (US Female)"},
    {"id": "en-US-BrianNeural", "name": "Brian (US Male)"},
    {"id": "en-GB-SoniaNeural", "name": "Sonia (UK Female)"},
    {"id": "en-GB-RyanNeural", "name": "Ryan (UK Male)"},
    {"id": "ja-JP-NanamiNeural", "name": "Nanami (JP Female)"},
    {"id": "ja-JP-KeitaNeural", "name": "Keita (JP Male)"},
    {"id": "zh-CN-XiaoxiaoNeural", "name": "Xiaoxiao (CN Female)"},
    {"id": "ko-KR-SunHiNeural", "name": "SunHi (KR Female)"},
]


class EdgeTTSProvider(TTSProvider):
    """
    TTS provider using Microsoft Edge's free TTS service.
    
    This is a zero-cost fallback that requires no API key.
    Quality is good for a free service, with many voice options.
    """

    def __init__(self, voice: str = "en-US-AvaNeural"):
        self._voice = voice

    @property
    def name(self) -> str:
        return "edge_tts"

    @property
    def display_name(self) -> str:
        return "Edge TTS (Free)"

    @property
    def voice(self) -> str:
        return self._voice

    @voice.setter
    def voice(self, value: str):
        self._voice = value

    async def synthesize_speech(
        self,
        text: str,
        voice: str | None = None,
    ) -> AsyncGenerator[bytes, None]:
        """Stream audio from Edge TTS."""
        selected_voice = voice or self._voice

        try:
            communicate = edge_tts.Communicate(text, selected_voice)
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    yield chunk["data"]
        except Exception as e:
            logger.error(f"Edge TTS error: {e}")

    async def is_available(self) -> bool:
        """Edge TTS is always available (no API key needed)."""
        try:
            # Quick test to verify the service is reachable
            communicate = edge_tts.Communicate("test", self._voice)
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    return True
                break
            return True
        except Exception:
            return False

    async def get_available_voices(self) -> list[dict]:
        """Return curated list of Edge TTS voices."""
        return EDGE_TTS_VOICES
