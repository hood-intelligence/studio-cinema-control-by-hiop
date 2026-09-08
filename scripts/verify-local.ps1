$ErrorActionPreference = "Stop"
$health = Invoke-RestMethod "http://127.0.0.1:8080/healthz"
$runtime = Invoke-RestMethod "http://127.0.0.1:8080/api/runtime"
if ($health.status -ne "ok") { throw "healthz failed" }
if (-not $runtime.google_adk) { throw "ADK marker failed" }
if (-not $runtime.clickhouse_mcp) { throw "ClickHouse MCP marker failed" }
if ($runtime.ibm_quantum_execution) { throw "IBM execution must be disabled" }
Write-Host "Health: OK" -ForegroundColor Green
Write-Host "Google ADK: PRESENT" -ForegroundColor Green
Write-Host "ClickHouse MCP: PRESENT" -ForegroundColor Green
Write-Host "IBM execution: DISABLED" -ForegroundColor Green
