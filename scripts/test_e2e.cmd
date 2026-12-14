@echo off
setlocal
cd /d "%~dp0.."
if not exist ".tmp" mkdir ".tmp"
set "TEMP=%CD%\.tmp"
set "TMP=%CD%\.tmp"
".venv\Scripts\python.exe" -m pytest tests/e2e --base-url=http://127.0.0.1:8000 --browser-channel=chrome -q
endlocal
