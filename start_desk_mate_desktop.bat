@echo off
REM ============================================================
REM  start_desk_mate_desktop.bat
REM  Double-clickable launcher for the Tauri DESKTOP OVERLAY.
REM  Equivalent to running:  start_desk_mate desktop
REM  (Double-clicking the plain start_desk_mate.bat passes no
REM   argument and would launch WEB mode instead.)
REM ============================================================
call "%~dp0start_desk_mate.bat" desktop
