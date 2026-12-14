$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"

Set-Location $root
$env:PYTHONPATH = Join-Path $root "backend"
& $python -m app.db.check_schema
