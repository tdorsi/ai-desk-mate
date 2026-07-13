"""
Configuration system for AI Desk Mate.
Loads settings from environment variables and a YAML config file.
"""

import os
import yaml
from pathlib import Path
from typing import Optional
from pydantic import BaseModel
from pydantic_settings import BaseSettings


# Base paths
BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"
PERSONAS_DIR = DATA_DIR / "personas"
PIPER_VOICES_DIR = DATA_DIR / "piper_voices"
WHISPER_MODELS_DIR = DATA_DIR / "whisper_models"
CONFIG_FILE = DATA_DIR / "config.yaml"


class LLMConfig(BaseModel):
    """LLM provider configuration."""
    provider: str = "openai"  # openai, llamacpp
    model: str = "gpt-4o-mini"
    base_url: Optional[str] = None  # For OpenAI-compatible endpoints (llama.cpp)
    local_base_url: str = "http://localhost:8080/v1"  # Default llama.cpp server endpoint
    temperature: float = 0.8
    max_tokens: int = 1024
    streaming: bool = True


class TTSConfig(BaseModel):
    """TTS provider configuration."""
    provider: str = "edge_tts"  # elevenlabs, edge_tts, piper
    voice: str = "en-US-AvaNeural"  # Default Edge TTS voice
    elevenlabs_voice_id: str = "21m00Tcm4TlvDq8ikWAM"  # Rachel
    elevenlabs_model: str = "eleven_monolingual_v1"
    piper_voice: str = "en_US-lessac-medium"  # Piper voice model name (in piper_voices/)
    speed: float = 1.0


class STTConfig(BaseModel):
    """Speech-to-text (voice input) configuration."""
    model: str = "base"  # faster-whisper: tiny, base, small, medium, large-v3
    language: Optional[str] = "en"  # None = autodetect
    device: str = "cpu"  # CPU — the GPU is reserved for a local LLM
    compute_type: str = "int8"  # int8 is fast + light on CPU


class PersonaConfig(BaseModel):
    """Persona configuration."""
    name: str = "default"
    display_name: str = "AI Companion"
    system_prompt: str = ""
    greeting: str = "Hello! I'm your AI desk mate. How can I help you today?"


class AppConfig(BaseModel):
    """Main application configuration."""
    llm: LLMConfig = LLMConfig()
    tts: TTSConfig = TTSConfig()
    stt: STTConfig = STTConfig()
    persona: PersonaConfig = PersonaConfig()
    max_history_length: int = 50


class Settings(BaseSettings):
    """Environment-based settings (secrets)."""
    openai_api_key: str = ""
    openai_api_base: str = "https://api.openai.com/v1"
    elevenlabs_api_key: str = ""

    class Config:
        env_file = str(BASE_DIR / ".env")
        env_file_encoding = "utf-8"


def load_config() -> AppConfig:
    """Load configuration from YAML file, falling back to defaults."""
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, "r") as f:
            data = yaml.safe_load(f) or {}
        return AppConfig(**data)
    return AppConfig()


def save_config(config: AppConfig) -> None:
    """Save configuration to YAML file."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        yaml.dump(config.model_dump(), f, default_flow_style=False)


def load_persona(name: str) -> PersonaConfig:
    """Load a persona configuration from the personas directory."""
    persona_file = PERSONAS_DIR / f"{name}.yaml"
    if persona_file.exists():
        with open(persona_file, "r") as f:
            data = yaml.safe_load(f) or {}
        return PersonaConfig(name=name, **data)
    return PersonaConfig(name=name)


def list_personas() -> list[str]:
    """List available persona names."""
    if not PERSONAS_DIR.exists():
        return ["default"]
    personas = []
    for f in PERSONAS_DIR.glob("*.yaml"):
        personas.append(f.stem)
    if not personas:
        personas.append("default")
    return sorted(personas)


# Global instances
settings = Settings()
