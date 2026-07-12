@echo off
REM ============================================================
REM  start_desk_mate.bat
REM  Launches the AI Desk Mate backend (FastAPI) and frontend
REM  in two separate windows.
REM
REM  Usage:
REM    start_desk_mate            -> frontend in WEB mode (POC)
REM    start_desk_mate desktop    -> frontend as Tauri overlay
REM ============================================================
setlocal

REM Project root = folder this script lives in (has a trailing backslash)
set "ROOT=%~dp0"

REM --- Choose frontend mode from first argument (default: web) ---
set "MODE=%~1"
if /I "%MODE%"=="desktop" (
    set "FRONTEND_CMD=npm run tauri -- dev"
    set "MODE_LABEL=Tauri desktop overlay"
) else (
    set "FRONTEND_CMD=npm run dev"
    set "MODE_LABEL=web browser  (http://localhost:1420)"
)

echo ==============================================
echo   Starting AI Desk Mate
echo   Backend  : FastAPI  (http://localhost:8000)
echo   Frontend : %MODE_LABEL%
echo ==============================================
echo.

REM --- Backend: use the project venv's Python (created with the
REM     3.12 interpreter that has the requirements installed).
REM     Falls back to system "python" if the venv is missing. ---
set "BACKEND_PY=python"
if exist "%ROOT%backend\venv\Scripts\python.exe" set "BACKEND_PY=%ROOT%backend\venv\Scripts\python.exe"
start "DeskMate Backend" /d "%ROOT%backend" powershell -NoExit -NoProfile -Command "$ErrorActionPreference='Continue'; & { & '%BACKEND_PY%' run.py } 2>&1 | Tee-Object -FilePath '%ROOT%deskmate_backend.log'"

REM --- Frontend: install deps first if missing (PowerShell ';' separator),
REM     then start. Output streams to the window AND a log for diagnosis. ---
set "FE_PREP="
if not exist "%ROOT%frontend\node_modules" set "FE_PREP=npm install; "
start "DeskMate Frontend" /d "%ROOT%frontend" powershell -NoExit -NoProfile -Command "$ErrorActionPreference='Continue'; & { %FE_PREP%%FRONTEND_CMD% } 2>&1 | Tee-Object -FilePath '%ROOT%deskmate_frontend.log'"

echo Both processes launched in their own PowerShell windows.
echo Output is streamed to those windows AND logged to:
echo   %ROOT%deskmate_backend.log
echo   %ROOT%deskmate_frontend.log
echo.
echo Keep BOTH windows open while using the app (the overlay needs them).
echo Close the windows (or press Ctrl+C in each) to stop the app.
endlocal
