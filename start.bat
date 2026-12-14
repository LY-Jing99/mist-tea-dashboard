@echo off
REM MIST TEA local launcher. Double-click this file to start the server.
cd /d "%~dp0"
".venv\Scripts\python.exe" run.py
if errorlevel 1 (
    echo.
    echo 启动失败。如果首次运行，请先双击 scripts\generate_data.cmd 生成数据。
    pause
)
