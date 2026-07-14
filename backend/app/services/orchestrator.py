"""
Orchestrator: Coordinates the interaction between providers and dialogue state.

This is the central service that ties together the LLM provider, TTS provider,
dialogue manager, and persona configuration.
"""

import logging
import re
from typing import AsyncGenerator, Optional

from ..core.config import (
    AppConfig,
    Settings,
    load_config,
    load_persona,
    save_config,
    list_personas,
)
from ..core.emotion_tags import (
    build_system_prompt,
    detect_emotion_from_tags,
    strip_emotion_tags,
)
from ..providers.base import LLMProvider, TTSProvider
from ..providers.llm.openai_provider import OpenAILLMProvider
from ..providers.llm.llamacpp_provider import LlamaCppLLMProvider
from ..providers.tts.elevenlabs_provider import ElevenLabsTTSProvider
from ..providers.tts.edge_tts_provider import EdgeTTSProvider
from ..providers.tts.piper_provider import PiperTTSProvider
from .dialogue_manager import DialogueManager
from .stt import WhisperTranscriber

logger = logging.getLogger(__name__)


# Keyword-based emotion detection patterns.
# Fallback only: emotion is primarily detected from the inline emotion tags
# ([happy], [giggles], ...) that the base system instruction asks the model
# to produce (see core/emotion_tags.py). These patterns cover responses
# where the model didn't emit any tag.
EMOTION_PATTERNS = {
    "happy": r"(?:haha|lol|great|wonderful|awesome|fantastic|excited|glad|happy|joy)",
    "sad": r"(?:sorry|unfortunately|sad|regret|miss|lonely|disappointed)",
    "surprised": r"(?:wow|oh!|amazing|incredible|unbelievable|no way)",
    "thinking": r"(?:hmm|let me think|consider|perhaps|maybe|interesting)",
    "angry": r"(?:frustrated|annoying|terrible|awful|hate|angry)",
}


class Orchestrator:
    """
    Central orchestration service for the AI Desk Mate.
    
    Manages provider lifecycle, routes messages through the pipeline,
    and coordinates between dialogue state and AI providers.
    """

    def __init__(self):
        self._config: AppConfig = load_config()
        self._settings: Settings = Settings()
        self._dialogue_manager: Optional[DialogueManager] = None
        self._llm_provider: Optional[LLMProvider] = None
        self._tts_provider: Optional[TTSProvider] = None
        self._transcriber: Optional[WhisperTranscriber] = None
        self._initialize()

    def _initialize(self) -> None:
        """Initialize all components based on current configuration."""
        # Load persona
        persona = load_persona(self._config.persona.name)
        self._config.persona = persona

        # Initialize dialogue manager. The system prompt is the base
        # instruction (no emoji; use [emotion] tags) + the persona's own
        # prompt, so every persona gets the emotion-tag behaviour without
        # editing each persona file.
        self._dialogue_manager = DialogueManager(
            max_history=self._config.max_history_length,
            system_prompt=build_system_prompt(persona.system_prompt),
        )

        # Initialize providers
        self._init_llm_provider()
        self._init_tts_provider()

        # Speech-to-text (constructed cheaply; the model is lazy-loaded on first use)
        stt = self._config.stt
        self._transcriber = WhisperTranscriber(
            model=stt.model,
            language=stt.language,
            device=stt.device,
            compute_type=stt.compute_type,
        )

        logger.info(
            f"Orchestrator initialized: LLM={self._config.llm.provider}, "
            f"TTS={self._config.tts.provider}, Persona={self._config.persona.name}"
        )

    def _init_llm_provider(self) -> None:
        """Initialize the LLM provider based on config."""
        cfg = self._config.llm

        if cfg.provider == "llamacpp":
            # Local llama.cpp server (OpenAI-compatible). Uses the configured
            # base_url, falling back to the local default; no API key required.
            self._llm_provider = LlamaCppLLMProvider(
                api_key=self._settings.openai_api_key,
                base_url=cfg.base_url or cfg.local_base_url,
                model=cfg.model,
            )
        else:
            self._llm_provider = OpenAILLMProvider(
                api_key=self._settings.openai_api_key,
                base_url=cfg.base_url or self._settings.openai_api_base,
                model=cfg.model,
            )

    def _init_tts_provider(self) -> None:
        """Initialize the TTS provider based on config."""
        cfg = self._config.tts

        if cfg.provider == "elevenlabs":
            self._tts_provider = ElevenLabsTTSProvider(
                api_key=self._settings.elevenlabs_api_key,
                voice_id=cfg.elevenlabs_voice_id,
                model=cfg.elevenlabs_model,
            )
        elif cfg.provider == "piper":
            self._tts_provider = PiperTTSProvider(voice=cfg.piper_voice)
        else:
            # Default to Edge TTS (free, no API key)
            self._tts_provider = EdgeTTSProvider(voice=cfg.voice)

    @property
    def config(self) -> AppConfig:
        return self._config

    @property
    def dialogue_manager(self) -> DialogueManager:
        return self._dialogue_manager

    @property
    def llm_provider(self) -> LLMProvider:
        return self._llm_provider

    @property
    def tts_provider(self) -> TTSProvider:
        return self._tts_provider

    async def transcribe(self, audio_bytes: bytes) -> str:
        """Transcribe voice-input audio to text (see WhisperTranscriber)."""
        return await self._transcriber.transcribe(audio_bytes)

    async def process_message(self, user_message: str) -> AsyncGenerator[dict, None]:
        """
        Process a user message through the full pipeline.
        
        Yields events:
            {"type": "text_chunk", "data": "..."}
            {"type": "text_done", "data": "full response"}
            {"type": "emotion", "data": "happy"}
            {"type": "audio_chunk", "data": bytes}
            {"type": "audio_done"}
        """
        # Add user message to history
        self._dialogue_manager.add_message("user", user_message)

        # Get messages for LLM
        messages = self._dialogue_manager.get_messages_for_llm()

        # Generate LLM response (streaming)
        full_response = ""
        async for chunk in self._llm_provider.generate_response(
            messages=messages,
            temperature=self._config.llm.temperature,
            max_tokens=self._config.llm.max_tokens,
            stream=True,
        ):
            full_response += chunk
            yield {"type": "text_chunk", "data": chunk}

        # Add assistant response to history (tags included, so the model
        # sees its own tag usage as context and stays consistent).
        self._dialogue_manager.add_message("assistant", full_response)

        # Detect emotion: inline emotion tags first ([happy], [giggles], ...)
        # with the old keyword regex as fallback for untagged responses.
        emotion = detect_emotion_from_tags(full_response) or self._detect_emotion(
            full_response
        )
        if emotion:
            yield {"type": "emotion", "data": emotion}

        # Signal text completion
        yield {"type": "text_done", "data": full_response}

        # Generate TTS audio.
        # ElevenLabs renders emotion tags as expressive speech, so the tagged
        # text is passed through; Edge TTS and Piper would read "[giggles]"
        # aloud literally, so the tags are stripped for them.
        if self._tts_provider.supports_emotion_tags:
            tts_text = full_response
        else:
            tts_text = strip_emotion_tags(full_response)

        if tts_text:
            async for audio_chunk in self._tts_provider.synthesize_speech(tts_text):
                yield {"type": "audio_chunk", "data": audio_chunk}

        yield {"type": "audio_done", "data": None}

    def _detect_emotion(self, text: str) -> Optional[str]:
        """Simple regex-based emotion detection from response text."""
        text_lower = text.lower()
        for emotion, pattern in EMOTION_PATTERNS.items():
            if re.search(pattern, text_lower):
                return emotion
        return None

    def update_config(
        self,
        llm_provider: Optional[str] = None,
        llm_model: Optional[str] = None,
        llm_base_url: Optional[str] = None,
        tts_provider: Optional[str] = None,
        tts_voice: Optional[str] = None,
        persona: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> None:
        """Update configuration and reinitialize affected components."""
        changed_llm = False
        changed_tts = False

        if llm_provider and llm_provider != self._config.llm.provider:
            self._config.llm.provider = llm_provider
            changed_llm = True

        if llm_model and llm_model != self._config.llm.model:
            self._config.llm.model = llm_model
            changed_llm = True

        if llm_base_url is not None:
            self._config.llm.base_url = llm_base_url or None
            changed_llm = True

        if temperature is not None:
            self._config.llm.temperature = temperature

        if max_tokens is not None:
            self._config.llm.max_tokens = max_tokens

        if tts_provider and tts_provider != self._config.tts.provider:
            self._config.tts.provider = tts_provider
            changed_tts = True

        if tts_voice:
            if self._config.tts.provider == "elevenlabs":
                self._config.tts.elevenlabs_voice_id = tts_voice
            elif self._config.tts.provider == "piper":
                self._config.tts.piper_voice = tts_voice
            else:
                self._config.tts.voice = tts_voice
            changed_tts = True

        if persona and persona != self._config.persona.name:
            new_persona = load_persona(persona)
            self._config.persona = new_persona
            # Keep the base emotion-tag instruction when switching personas.
            self._dialogue_manager.system_prompt = build_system_prompt(
                new_persona.system_prompt
            )
            self._dialogue_manager.clear_history()

        # Reinitialize changed providers
        if changed_llm:
            self._init_llm_provider()
        if changed_tts:
            self._init_tts_provider()

        # Save config
        save_config(self._config)
        logger.info("Configuration updated and saved")

    async def get_voices_for_provider(self, provider: str) -> list[dict]:
        """List available voices for a TTS provider without switching to it.

        Lets the settings panel show the correct voices for a provider the user
        has selected but not yet applied.
        """
        if provider == self._config.tts.provider:
            return await self._tts_provider.get_available_voices()
        if provider == "piper":
            return await PiperTTSProvider(voice=self._config.tts.piper_voice).get_available_voices()
        if provider == "elevenlabs":
            return await ElevenLabsTTSProvider(
                api_key=self._settings.elevenlabs_api_key,
                voice_id=self._config.tts.elevenlabs_voice_id,
                model=self._config.tts.elevenlabs_model,
            ).get_available_voices()
        return await EdgeTTSProvider(voice=self._config.tts.voice).get_available_voices()

    def get_available_personas(self) -> list[str]:
        """Get list of available persona names."""
        return list_personas()

    def get_greeting(self) -> str:
        """Get the current persona's greeting message."""
        return self._config.persona.greeting
