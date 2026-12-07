$ErrorActionPreference = "Stop"
if (-not $env:GOOGLE_CLOUD_PROJECT) { throw "Set GOOGLE_CLOUD_PROJECT first." }
$region = if ($env:GOOGLE_CLOUD_LOCATION) { $env:GOOGLE_CLOUD_LOCATION } else { "us-central1" }
$service = "studio-cinema-control-hiop"

gcloud config set project $env:GOOGLE_CLOUD_PROJECT
gcloud run deploy $service `
  --source . `
  --region $region `
  --no-allow-unauthenticated `
  --set-env-vars "GOOGLE_GENAI_USE_VERTEXAI=TRUE,GOOGLE_CLOUD_PROJECT=$($env:GOOGLE_CLOUD_PROJECT),GOOGLE_CLOUD_LOCATION=$region,GEMINI_MODEL=gemini-2.5-flash,HIOP_CLICKHOUSE_REQUIRED=true,IBM_QUANTUM_EXECUTION_ENABLED=false"

Write-Host "Inject ClickHouse credentials, HIOP_APPROVAL_SECRET and HIOP_API_TOKENS with Secret Manager before use. Grant roles/run.invoker only to authorized principals." -ForegroundColor Yellow
