"""
AI Desk Mate - Backend Application Entry Point

FastAPI application with WebSocket and REST endpoints for the AI companion.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import router
from .api.websocket import websocket_endpoint
from .services.orchestrator import Orchestrator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Global application state
app_state: dict = {
    "orchestrator": None,
    "clients": set(),
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting AI Desk Mate backend...")
    app_state["orchestrator"] = Orchestrator()
    logger.info("Backend ready!")
    yield
    # Shutdown
    logger.info("Shutting down AI Desk Mate backend...")
    app_state["clients"].clear()


# Create FastAPI app
app = FastAPI(
    title="AI Desk Mate",
    description="Backend API for the AI Desk Mate companion",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS middleware (allow Tauri frontend)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tauri uses custom protocol
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include REST routes
app.include_router(router)


# WebSocket endpoint
@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket):
    await websocket_endpoint(websocket)


@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "name": "AI Desk Mate Backend",
        "version": "0.1.0",
        "status": "running",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
