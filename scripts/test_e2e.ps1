$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
$tmp = Join-Path $root ".tmp"

New-Item -ItemType Directory -Path $tmp -Force | Out-Null
$env:TEMP = $tmp
$env:TMP = $tmp

Set-Location $root
& $python -m pytest tests/e2e --base-url=http://127.0.0.1:8000 --browser-channel=chrome -q
