$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"

Set-Location $root
$env:PYTHONPATH = Join-Path $root "backend"
$tmp = Join-Path $root ".tmp"
New-Item -ItemType Directory -Path $tmp -Force | Out-Null
$env:TEMP = $tmp
$env:TMP = $tmp
& $python -m etl.generate_data --reset @args
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python -m etl.validate_data
