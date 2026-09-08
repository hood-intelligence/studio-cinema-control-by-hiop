$ErrorActionPreference = "Stop"

Write-Host "STUDIO CINEMA CONTROL BY HIOP - PREFLIGHT" -ForegroundColor Cyan

$required = @("python", "gcloud")
foreach ($cmd in $required) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        throw "$cmd not found in PATH"
    }
}

if (-not (Test-Path ".env")) {
    throw ".env missing. Copy .env.example and configure it."
}

Get-Content .env | ForEach-Object {
    if ($_ -match '^\s*#' -or $_ -notmatch '=') {
        return
    }

    $name,$value = $_ -split '=',2
    [Environment]::SetEnvironmentVariable(
        $name.Trim(),
        $value.Trim(),
        'Process'
    )
}

if (
    -not $env:GOOGLE_CLOUD_PROJECT -or
    $env:GOOGLE_CLOUD_PROJECT -eq "your-google-cloud-project"
) {
    throw "GOOGLE_CLOUD_PROJECT is not configured"
}

if (
    -not $env:HIOP_APPROVAL_SECRET -or
    $env:HIOP_APPROVAL_SECRET -like "replace-*"
) {
    throw "HIOP_APPROVAL_SECRET is not configured"
}

if (
    $env:IBM_QUANTUM_EXECUTION_ENABLED -and
    $env:IBM_QUANTUM_EXECUTION_ENABLED.ToLower() -eq "true"
) {
    Write-Host "IBM QP0 local simulator enabled. ibm_called must remain false."
}

gcloud auth application-default print-access-token *> $null

if ($LASTEXITCODE -ne 0) {
    throw "Google ADC unavailable. Run gcloud auth application-default login"
}

$hostName = if ($env:CLICKHOUSE_HOST) {
    $env:CLICKHOUSE_HOST
}
else {
    "127.0.0.1"
}

$port = if ($env:CLICKHOUSE_PORT) {
    [int]$env:CLICKHOUSE_PORT
}
else {
    8123
}

$tcp = Test-NetConnection `
    -ComputerName $hostName `
    -Port $port `
    -WarningAction SilentlyContinue

if (-not $tcp.TcpTestSucceeded) {
    throw "ClickHouse not reachable at ${hostName}:$port"
}

python -m compileall -q backend

$js = Join-Path (Get-Location) "index-check.js"
if (Test-Path $js) {
    node --check $js
    if ($LASTEXITCODE -ne 0) { throw "index-check.js failed node --check" }
}

$venvScripts = Join-Path (Get-Location) ".venv\Scripts"
if (Test-Path $venvScripts) {
    $env:PATH = "$venvScripts;$env:PATH"
}

if (Get-Command mcp-clickhouse -ErrorAction SilentlyContinue) {
    Write-Host "mcp-clickhouse: $(Get-Command mcp-clickhouse | Select-Object -ExpandProperty Source)"
} else {
    Write-Host "mcp-clickhouse not on PATH until .venv\\Scripts is prepended (run-local.ps1 does this)." -ForegroundColor Yellow
}

Write-Host "PREFLIGHT PASS" -ForegroundColor Green
Write-Host "Google ADC: OK"
Write-Host "ClickHouse: TCP reachable"

pytest -q

if ($LASTEXITCODE -ne 0) {
    throw "Tests failed"
}

Write-Host "PREFLIGHT PASS" -ForegroundColor Green
Write-Host "Google ADC: OK" -ForegroundColor Green
Write-Host "ClickHouse: TCP reachable" -ForegroundColor Green
Write-Host "Authority tests: PASS" -ForegroundColor Green
Write-Host "Next: run scripts\run-local.ps1 and perform the credentialed end-to-end demo." -ForegroundColor Yellow
