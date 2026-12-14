@echo off
setlocal
cd /d "%~dp0.."
set "PYTHONPATH=%CD%\backend"
".venv\Scripts\python.exe" -m app.analytics.report
endlocal
