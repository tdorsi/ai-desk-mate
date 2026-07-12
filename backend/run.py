"""
Convenience script to run the AI Desk Mate backend server.
"""

import os

import uvicorn

if __name__ == "__main__":
    # Hot-reload is a development-only convenience. With reload=True uvicorn
    # runs a supervisor + worker; when the app calls /api/shutdown (the Quit
    # flow), killing the worker leaves the supervisor holding the port, so the
    # backend never fully stops and :8000 stays bound. Default reload OFF so
    # Quit exits cleanly and the port is freed; opt in with DEV_RELOAD=1 while
    # developing the backend.
    dev_reload = os.getenv("DEV_RELOAD") == "1"
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=dev_reload,
        log_level="info",
    )
