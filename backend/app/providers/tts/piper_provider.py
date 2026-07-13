"""
Piper TTS Provider implementation.

Local, CPU-based neural TTS via the piper-tts package (bundles onnxruntime and
espeak-ng phonemization). No API key or network access is needed once a voice
model is present.

Voice models (`<name>.onnx` + `<name>.onnx.json`) live in
`backend/data/piper_voices/` and are downloaded separately — they are large and
not redistributed in the repo. See that directory's README.md for the download
command. Synthesis returns a complete WAV per utterance (the frontend detects
the RIFF container and plays it as audio/wav).
"""

import asyncio
import io
import logging
import wave
from pathlib import Path
from typing import AsyncGenerator

from ...core.config import PIPER_VOICES_DIR
from ..base import TTSProvider

logger = logging.getLogger(__name__)


class PiperTTSProvider(TTSProvider):
    """Local neural TTS using Piper (runs on CPU)."""

    def __init__(self, voice: str = "en_US-lessac-medium", voices_dir: Path = PIPER_VOICES_DIR):
        self._voice_name = voice
        self._voices_dir = Path(voices_dir)
        self._voice_obj = None
        self._loaded_name: str | None = None

    @property
    def name(self) -> str:
        return "piper"

    @property
    def display_name(self) -> str:
        return "Piper (Local)"

    def _model_path(self, voice: str) -> Path:
        return self._voices_dir / f"{voice}.onnx"

    def _get_voice(self, voice: str):
        """Lazy-load and cache the PiperVoice, reloading if the name changed."""
        if self._voice_obj is not None and self._loaded_name == voice:
            return self._voice_obj

        from piper import PiperVoice  # imported lazily so the dep is optional

        model = self._model_path(voice)
        if not model.exists():
            raise FileNotFoundError(f"Piper voice model not found: {model}")

        # use_cuda defaults to False — Piper runs on CPU (GPU is reserved for the LLM).
        self._voice_obj = PiperVoice.load(str(model))
        self._loaded_name = voice
        return self._voice_obj

    def _synthesize_wav_bytes(self, text: str, voice: str) -> bytes:
        v = self._get_voice(voice)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav_file:
            v.synthesize_wav(text, wav_file)
        return buf.getvalue()

    async def synthesize_speech(
        self,
        text: str,
        voice: str | None = None,
    ) -> AsyncGenerator[bytes, None]:
        """Synthesize the full text to a single WAV chunk."""
        selected = voice or self._voice_name
        try:
            # Piper is synchronous and CPU-bound; keep it off the event loop.
            data = await asyncio.to_thread(self._synthesize_wav_bytes, text, selected)
            yield data
        except Exception as e:
            logger.error(f"Piper TTS error: {e}")

    async def is_available(self) -> bool:
        """Available when the configured voice model file is present."""
        return self._model_path(self._voice_name).exists()

    async def get_available_voices(self) -> list[dict]:
        """List voice models found in the voices directory."""
        if not self._voices_dir.exists():
            return []
        return [
            {"id": p.stem, "name": p.stem}
            for p in sorted(self._voices_dir.glob("*.onnx"))
        ]
