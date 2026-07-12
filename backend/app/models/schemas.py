"""
Pydantic models for request/response schemas and WebSocket messages.
"""

from enum import Enum
from typing import Optional, Any
from pydantic import BaseModel


class WSMessageType(str, Enum):
    """WebSocket message types."""
    # Client -> Server
    CHAT = "chat"
    CONFIG_UPDATE = "config_update"
    INTERRUPT = "interrupt"
    
    # Server -> Client
    TEXT_CHUNK = "text_chunk"
    TEXT_DONE = "text_done"
    AUDIO_CHUNK = "audio_chunk"
    AUDIO_DONE = "audio_done"
    EMOTION = "emotion"
    ERROR = "error"
    STATUS = "status"


class WSMessage(BaseModel):
    """WebSocket message envelope."""
    type: WSMessageType
    data: Any = None
    metadata: Optional[dict] = None


class ChatMessage(BaseModel):
    """A single chat message."""
    role: str  # "user", "assistant", "system"
    content: str


class ChatRequest(BaseModel):
    """REST API chat request."""
    message: str
    stream: bool = True


class ChatResponse(BaseModel):
    """REST API chat response (non-streaming)."""
    message: str
    emotion: Optional[str] = None


class ConfigUpdateRequest(BaseModel):
    """Request to update configuration."""
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None
    llm_base_url: Optional[str] = None
    tts_provider: Optional[str] = None
    tts_voice: Optional[str] = None
    persona: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None


class ProviderInfo(BaseModel):
    """Information about an available provider."""
    name: str
    display_name: str
    type: str  # "llm" or "tts"
    requires_api_key: bool = False
    available_models: list[str] = []


class StatusResponse(BaseModel):
    """System status response."""
    status: str = "ok"
    active_llm: str = ""
    active_tts: str = ""
    active_persona: str = ""
    connected_clients: int = 0
