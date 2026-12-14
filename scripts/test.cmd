@echo off
setlocal
cd /d "%~dp0.."
".venv\Scripts\python.exe" -m pytest tests -m "not e2e"
endlocal
