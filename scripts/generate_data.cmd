@echo off
setlocal
cd /d "%~dp0.."
set "PYTHONPATH=%CD%\backend"
if not exist "data" mkdir "data"
if not exist ".tmp" mkdir ".tmp"
set "TEMP=%CD%\.tmp"
set "TMP=%CD%\.tmp"
".venv\Scripts\python.exe" -m etl.generate_data --reset %*
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m etl.validate_data
endlocal
