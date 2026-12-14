$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    throw "Virtual environment not found. Create it first: python -m venv .venv"
}

Set-Location $root
$env:PYTHONPATH = Join-Path $root "backend"
& $python -c "from app.db.init_db import init_db; print(init_db())"
