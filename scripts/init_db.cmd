@echo off
setlocal
cd /d "%~dp0.."
set "PYTHONPATH=%CD%\backend"
".venv\Scripts\python.exe" -c "from app.db.init_db import init_db; print(init_db())"
endlocal
