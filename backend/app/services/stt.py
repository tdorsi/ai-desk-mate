"""
Speech-to-text (voice input) via faster-whisper.

Runs on CPU (the GPU is reserved for a local LLM). The Whisper model is heavy to
load (~10s) so it is lazy-loaded once on the first transcription and cached; the
CPU-bound transcribe call runs in a worker thread so it never blocks the event
loop. Models auto-download into data/whisper_models/ (gitignored).
"""

import asyncio
import io
import logging
from pathlib import Path
from typing import Optional

from ..core.config import WHISPER_MODELS_DIR

logger = logging.getLogger(__name__)


class WhisperTranscriber:
    """Transcribes audio bytes to text using faster-whisper (CPU)."""

    def __init__(
        self,
        model: str = "base",
        language: Optional[str] = "en",
        device: str = "cpu",
        compute_type: str = "int8",
        download_root: Path = WHISPER_MODELS_DIR,
    ):
        self._model_name = model
        self._language = language
        self._device = device
        self._compute_type = compute_type
        self._download_root = str(download_root)
        self._model = None

    def _load(self):
        """Lazy-load and cache the Whisper model."""
        if self._model is None:
            from faster_whisper import WhisperModel  # imported lazily

            logger.info(f"Loading Whisper model '{self._model_name}' ({self._device}/{self._compute_type})…")
            self._model = WhisperModel(
                self._model_name,
                device=self._device,
                compute_type=self._compute_type,
                download_root=self._download_root,
            )
            logger.info("Whisper model loaded")
        return self._model

    def _transcribe_sync(self, audio_bytes: bytes) -> str:
        model = self._load()
        segments, _ = model.transcribe(io.BytesIO(audio_bytes), language=self._language)
        return " ".join(segment.text.strip() for segment in segments).strip()

    async def transcribe(self, audio_bytes: bytes) -> str:
        """Transcribe encoded audio (any ffmpeg-decodable format) to text."""
        try:
            return await asyncio.to_thread(self._transcribe_sync, audio_bytes)
        except Exception as e:
            logger.error(f"Whisper transcription error: {e}")
            return ""
