"""
REST API endpoints for the AI Desk Mate backend.

These endpoints provide configuration management, status checks,
and non-streaming interactions.
"""

import asyncio
import logging
import os
import signal

from fastapi import APIRouter, HTTPException, Request

from ..core.config import load_config, list_personas, load_persona
from ..models.schemas import (
    ConfigUpdateRequest,
    ProviderInfo,
    StatusResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["api"])


def get_orchestrator():
    """Get the global orchestrator instance."""
    from ..main import app_state
    return app_state["orchestrator"]


@router.get("/status", response_model=StatusResponse)
async def get_status():
    """Get current system status."""
    orchestrator = get_orchestrator()
    return StatusResponse(
        status="ok",
        active_llm=f"{orchestrator.llm_provider.display_name} ({orchestrator.config.llm.model})",
        active_tts=orchestrator.tts_provider.display_name,
        active_persona=orchestrator.config.persona.display_name,
        connected_clients=app_state_clients_count(),
    )


@router.get("/config")
async def get_config():
    """Get current configuration."""
    orchestrator = get_orchestrator()
    config = orchestrator.config
    return {
        "llm": {
            "provider": config.llm.provider,
            "model": config.llm.model,
            "base_url": config.llm.base_url,
            "temperature": config.llm.temperature,
            "max_tokens": config.llm.max_tokens,
        },
        "tts": {
            "provider": config.tts.provider,
            "voice": (
                config.tts.elevenlabs_voice_id if config.tts.provider == "elevenlabs"
                else config.tts.piper_voice if config.tts.provider == "piper"
                else config.tts.voice
            ),
        },
        "persona": {
            "name": config.persona.name,
            "display_name": config.persona.display_name,
            "greeting": config.persona.greeting,
        },
    }


@router.post("/config")
async def update_config(request: ConfigUpdateRequest):
    """Update configuration."""
    orchestrator = get_orchestrator()
    orchestrator.update_config(
        llm_provider=request.llm_provider,
        llm_model=request.llm_model,
        llm_base_url=request.llm_base_url,
        tts_provider=request.tts_provider,
        tts_voice=request.tts_voice,
        persona=request.persona,
        temperature=request.temperature,
        max_tokens=request.max_tokens,
    )
    return {"status": "ok", "message": "Configuration updated"}


@router.get("/personas")
async def get_personas():
    """List available personas."""
    personas = list_personas()
    result = []
    for name in personas:
        persona = load_persona(name)
        result.append({
            "name": persona.name,
            "display_name": persona.display_name,
            "greeting": persona.greeting,
        })
    return result


@router.get("/providers")
async def get_providers():
    """List available providers."""
    return {
        "llm": [
            {
                "name": "openai",
                "display_name": "OpenAI (GPT)",
                "requires_api_key": True,
                "models": ["gpt-4o-mini", "gpt-4o", "gpt-4-turbo", "gpt-3.5-turbo"],
            },
            {
                "name": "llamacpp",
                "display_name": "llama.cpp (Local)",
                "requires_api_key": False,
                "models": ["local-model"],
                "note": "Point base_url to your llama.cpp server (e.g., http://localhost:8080/v1)",
            },
        ],
        "tts": [
            {
                "name": "edge_tts",
                "display_name": "Edge TTS (Free)",
                "requires_api_key": False,
            },
            {
                "name": "elevenlabs",
                "display_name": "ElevenLabs",
                "requires_api_key": True,
            },
            {
                "name": "piper",
                "display_name": "Piper (Local)",
                "requires_api_key": False,
                "note": "Runs locally on CPU. Requires a voice model in data/piper_voices/ (see its README).",
            },
        ],
    }


@router.get("/llm/health")
async def llm_health(base_url: str | None = None):
    """Report whether an OpenAI-compatible LLM endpoint is reachable.

    With no arguments, checks the currently active LLM provider. Pass `base_url`
    to probe a specific endpoint (e.g. a llama.cpp server URL typed into the
    settings panel before it has been applied).
    """
    orchestrator = get_orchestrator()

    if base_url:
        from ..providers.llm.llamacpp_provider import LlamaCppLLMProvider
        probe = LlamaCppLLMProvider(
            api_key="",
            base_url=base_url,
            model=orchestrator.config.llm.model,
        )
        return {"base_url": base_url, "reachable": await probe.is_available()}

    provider = orchestrator.llm_provider
    return {
        "provider": provider.name,
        "display_name": provider.display_name,
        "reachable": await provider.is_available(),
    }


@router.get("/tts/voices")
async def get_tts_voices(provider: str | None = None):
    """Get available voices for a TTS provider.

    Defaults to the active provider. Pass `provider` to list another provider's
    voices (so the settings panel can populate voices for a selection that has
    not been applied yet).
    """
    orchestrator = get_orchestrator()
    if provider:
        return await orchestrator.get_voices_for_provider(provider)
    return await orchestrator.tts_provider.get_available_voices()


@router.post("/transcribe")
async def transcribe(request: Request):
    """Transcribe voice-input audio to text.

    The request body is the raw recorded audio (any ffmpeg-decodable format,
    e.g. the WebM/Opus produced by the browser's MediaRecorder). Returns the
    transcript; the frontend then sends it through the normal chat WebSocket.
    """
    audio = await request.body()
    if not audio:
        raise HTTPException(status_code=400, detail="Empty audio body")

    orchestrator = get_orchestrator()
    text = await orchestrator.transcribe(audio)
    return {"text": text}


@router.post("/shutdown")
async def shutdown():
    """Gracefully stop the backend server.

    Called by the desktop app on quit (tray "Quit" or Ctrl+Q) so a backend
    launched by the batch scripts stops cleanly instead of lingering.

    Signals our own process after the response is scheduled, which lets
    uvicorn run its normal shutdown sequence (closing WebSockets and firing
    the FastAPI lifespan shutdown).

    Platform note: on Windows (where the launcher scripts run the backend),
    `os.kill(pid, signal.CTRL_BREAK_EVENT)` only works for console process
    groups and SIGTERM is emulated as an unconditional terminate, so we use
    SIGINT/CTRL_C-style interruption there — uvicorn treats it exactly like
    Ctrl+C and shuts down gracefully. When started via run.py the reloader
    supervisor also exits once its worker stops.
    """
    logger.info("Shutdown requested via /api/shutdown")

    async def _terminate() -> None:
        # Give the HTTP response a moment to flush before signalling.
        await asyncio.sleep(0.2)
        sig = signal.SIGINT if os.name == "nt" else signal.SIGTERM
        os.kill(os.getpid(), sig)

    asyncio.get_running_loop().create_task(_terminate())
    return {"status": "ok", "message": "Backend shutting down"}


@router.post("/chat/clear")
async def clear_history():
    """Clear conversation history."""
    orchestrator = get_orchestrator()
    orchestrator.dialogue_manager.clear_history()
    return {"status": "ok", "message": "History cleared"}


@router.get("/chat/history")
async def get_history():
    """Get conversation history."""
    orchestrator = get_orchestrator()
    history = orchestrator.dialogue_manager.history
    return [{"role": msg.role, "content": msg.content} for msg in history]


def app_state_clients_count() -> int:
    """Get connected WebSocket clients count."""
    from ..main import app_state
    return len(app_state.get("clients", set()))
