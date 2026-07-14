"""
Abstract base classes for the Provider Abstraction Layer.
All LLM and TTS providers must implement these interfaces.
"""

from abc import ABC, abstractmethod
from typing import AsyncGenerator


class LLMProvider(ABC):
    """
    Abstract base class for Language Model providers.
    
    All LLM implementations must inherit from this class and implement
    the generate_response method. The interface is designed to be compatible
    with OpenAI's API pattern, making it easy to swap between cloud and
    local providers (e.g., llama.cpp server).
    """

    @abstractmethod
    async def generate_response(
        self,
        messages: list[dict],
        temperature: float = 0.8,
        max_tokens: int = 1024,
        stream: bool = True,
    ) -> AsyncGenerator[str, None]:
        """
        Generate a response from the language model.
        
        Args:
            messages: List of message dicts with 'role' and 'content' keys.
            temperature: Sampling temperature (0.0 - 2.0).
            max_tokens: Maximum tokens to generate.
            stream: Whether to stream the response.
            
        Yields:
            Text chunks as they are generated.
        """
        yield ""  # pragma: no cover

    @abstractmethod
    async def is_available(self) -> bool:
        """Check if the provider is configured and reachable."""
        ...

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider identifier name."""
        ...

    @property
    @abstractmethod
    def display_name(self) -> str:
        """Human-readable provider name."""
        ...


class TTSProvider(ABC):
    """
    Abstract base class for Text-to-Speech providers.
    
    All TTS implementations must inherit from this class and implement
    the synthesize_speech method. Audio should be streamed as chunks
    for low-latency playback.
    """

    @abstractmethod
    async def synthesize_speech(
        self,
        text: str,
        voice: str | None = None,
    ) -> AsyncGenerator[bytes, None]:
        """
        Synthesize speech from text.
        
        Args:
            text: The text to convert to speech.
            voice: Optional voice identifier override.
            
        Yields:
            Audio data chunks (MP3 format preferred for web compatibility).
        """
        yield b""  # pragma: no cover

    @abstractmethod
    async def is_available(self) -> bool:
        """Check if the provider is configured and reachable."""
        ...

    @abstractmethod
    async def get_available_voices(self) -> list[dict]:
        """Return list of available voices with id and name."""
        ...

    @property
    def supports_emotion_tags(self) -> bool:
        """Whether the engine natively renders inline emotion tags.

        ElevenLabs interprets tags like [excited], [whispers], [giggles] as
        expressive-speech directives, so they are passed through unchanged.
        Engines that would read the tags aloud literally (Edge TTS, Piper)
        keep the default False, and the orchestrator strips the tags from
        the text before synthesis.
        """
        return False

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider identifier name."""
        ...

    @property
    @abstractmethod
    def display_name(self) -> str:
        """Human-readable provider name."""
        ...
