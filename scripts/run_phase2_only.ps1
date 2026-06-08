# Solo FASE 2 (con Redis) — usar si la fase 1 ya se ejecuto
$ErrorActionPreference = "Stop"
$Compose = "docker compose -f `"$PSScriptRoot\..\docker-compose.yml`""
$composeFile = Join-Path $PSScriptRoot "..\docker-compose.yml"

function Write-Pause($msg, $seconds) {
    Write-Host ""
    Write-Host ">>> PAUSA [$seconds s]: $msg" -ForegroundColor Yellow
    Write-Host "    Grafana: http://localhost:3001/d/skyconnect-obs" -ForegroundColor Yellow
    Start-Sleep -Seconds $seconds
}

Write-Host "FASE 2 - CON Redis" -ForegroundColor Cyan
$env:CACHE_ENABLED = "true"
Invoke-Expression "$Compose exec -T redis redis-cli FLUSHDB"
Invoke-Expression "$Compose up -d --build backend"
Start-Sleep -Seconds 10

Write-Pause "Prepara Grafana para la prueba con Redis" 45

Write-Host "Iniciando Locust -> results/after" -ForegroundColor Green
$job = Start-Job -ScriptBlock {
    param($File)
    docker compose -f $File run --rm locust `
        -f locustfile.py --host=http://backend:8000 `
        --users 1000 --spawn-rate 50 --run-time 5m --headless --csv=results/after
} -ArgumentList $composeFile

Start-Sleep -Seconds 90
Write-Pause "CAPTURA 3 (con Redis): latencia, P95, RPS, Cache Hit Ratio, CPU/mem" 120
Start-Sleep -Seconds 150
Write-Pause "CAPTURA 4 (con Redis): estado final" 90

Wait-Job -Job $job | Out-Null
Receive-Job -Job $job -ErrorAction SilentlyContinue | Out-Host
Remove-Job -Job $job -Force

python "$PSScriptRoot\compare_results.py"
Write-Host "Fase 2 completada." -ForegroundColor Green
