@echo off
title Free AI Hub
cd /d "%~dp0"
set "PY=python"
if exist "%~dp0.venv\Scripts\python.exe" set "PY=%~dp0.venv\Scripts\python.exe"
if exist "%USERPROFILE%\local-agent-os\.venv\Scripts\python.exe" set "PY=%USERPROFILE%\local-agent-os\.venv\Scripts\python.exe"
"%PY%" free_ai_hub.py serve
if errorlevel 1 pause
