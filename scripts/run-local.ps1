$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv")) { py -3.12 -m venv .venv }

$python = Join-Path (Get-Location) ".venv\Scripts\python.exe"
$venvScripts = Join-Path (Get-Location) ".venv\Scripts"
$env:PATH = "$venvScripts;$env:PATH"

& $python -m pip install --upgrade pip
& $python -m pip install -r requirements.txt
& $python -m pip install pytest httpx ruff

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env. Set GOOGLE_CLOUD_PROJECT and HIOP_APPROVAL_SECRET, then rerun." -ForegroundColor Yellow
    exit 2
}

Get-Content .env | ForEach-Object {
    if ($_ -match '^\s*#' -or $_ -notmatch '=') { return }
    $name,$value = $_ -split '=',2
    [Environment]::SetEnvironmentVariable($name.Trim(), $value.Trim(), 'Process')
}

gcloud auth application-default print-access-token *> $null
if ($LASTEXITCODE -ne 0) {
    throw "Google Application Default Credentials missing. Run: gcloud auth application-default login"
}

& $python -c "import mcp, fastapi, uvicorn; print('PYTHON RUNTIME DEPENDENCIES: PASS')"

Write-Host "Starting Studio Cinema Control by HIOP on http://127.0.0.1:8080" -ForegroundColor Green

& $python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8080

