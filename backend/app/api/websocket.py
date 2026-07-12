"""
WebSocket endpoint for real-time communication between frontend and backend.

Handles streaming text and audio responses, configuration updates,
and interrupt signals.
"""

import asyncio
import base64
import json
import logging

from fastapi import WebSocket, WebSocketDisconnect

from ..models.schemas import WSMessageType

logger = logging.getLogger(__name__)


async def websocket_endpoint(websocket: WebSocket):
    """
    Main WebSocket handler for client communication.
    
    Protocol:
        Client sends JSON messages with 'type' and 'data' fields.
        Server responds with streaming events of various types.
    """
    from ..main import app_state

    await websocket.accept()
    app_state["clients"].add(websocket)
    orchestrator = app_state["orchestrator"]

    logger.info(f"WebSocket client connected. Total: {len(app_state['clients'])}")

    # Send greeting on connect
    greeting = orchestrator.get_greeting()
    await websocket.send_json({
        "type": WSMessageType.STATUS,
        "data": {
            "message": greeting,
            "persona": orchestrator.config.persona.display_name,
        },
    })

    try:
        while True:
            # Receive message from client
            raw_message = await websocket.receive_text()
            message = json.loads(raw_message)
            msg_type = message.get("type", "")
            msg_data = message.get("data", "")

            if msg_type == WSMessageType.CHAT:
                # Process chat message
                await handle_chat(websocket, orchestrator, msg_data)

            elif msg_type == WSMessageType.CONFIG_UPDATE:
                # Update configuration
                await handle_config_update(websocket, orchestrator, msg_data)

            elif msg_type == WSMessageType.INTERRUPT:
                # Handle interrupt (stop current generation)
                logger.info("Client requested interrupt")
                # Future: implement cancellation token

            else:
                await websocket.send_json({
                    "type": WSMessageType.ERROR,
                    "data": f"Unknown message type: {msg_type}",
                })

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        app_state["clients"].discard(websocket)
        logger.info(f"Client removed. Total: {len(app_state['clients'])}")


async def handle_chat(websocket: WebSocket, orchestrator, user_message: str):
    """Handle a chat message and stream the response."""
    try:
        async for event in orchestrator.process_message(user_message):
            event_type = event["type"]
            event_data = event["data"]

            if event_type == "text_chunk":
                await websocket.send_json({
                    "type": WSMessageType.TEXT_CHUNK,
                    "data": event_data,
                })

            elif event_type == "text_done":
                await websocket.send_json({
                    "type": WSMessageType.TEXT_DONE,
                    "data": event_data,
                })

            elif event_type == "emotion":
                await websocket.send_json({
                    "type": WSMessageType.EMOTION,
                    "data": event_data,
                })

            elif event_type == "audio_chunk":
                # Encode audio bytes as base64 for JSON transport
                audio_b64 = base64.b64encode(event_data).decode("utf-8")
                await websocket.send_json({
                    "type": WSMessageType.AUDIO_CHUNK,
                    "data": audio_b64,
                })

            elif event_type == "audio_done":
                await websocket.send_json({
                    "type": WSMessageType.AUDIO_DONE,
                    "data": None,
                })

    except Exception as e:
        logger.error(f"Error processing chat: {e}")
        await websocket.send_json({
            "type": WSMessageType.ERROR,
            "data": str(e),
        })


async def handle_config_update(websocket: WebSocket, orchestrator, config_data: dict):
    """Handle a configuration update request."""
    try:
        orchestrator.update_config(
            llm_provider=config_data.get("llm_provider"),
            llm_model=config_data.get("llm_model"),
            llm_base_url=config_data.get("llm_base_url"),
            tts_provider=config_data.get("tts_provider"),
            tts_voice=config_data.get("tts_voice"),
            persona=config_data.get("persona"),
            temperature=config_data.get("temperature"),
            max_tokens=config_data.get("max_tokens"),
        )
        await websocket.send_json({
            "type": WSMessageType.STATUS,
            "data": {"message": "Configuration updated successfully"},
        })
    except Exception as e:
        logger.error(f"Config update error: {e}")
        await websocket.send_json({
            "type": WSMessageType.ERROR,
            "data": f"Configuration update failed: {str(e)}",
        })
