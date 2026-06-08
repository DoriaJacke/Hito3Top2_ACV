# SkyConnect — Pruebas de carga con pausas para capturas en Grafana
# Uso: .\scripts\run_tests_with_screenshots.ps1

$ErrorActionPreference = "Stop"
$Compose = "docker compose -f `"$PSScriptRoot\..\docker-compose.yml`""
$ResultsDir = Join-Path $PSScriptRoot "..\locust\results"

function Write-Phase($msg) {
    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host " $msg" -ForegroundColor Cyan
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host ""
}

function Write-Pause($msg, $seconds) {
    Write-Host ""
    Write-Host ">>> PAUSA [$seconds s]: $msg" -ForegroundColor Yellow
    Write-Host "    Grafana: http://localhost:3001/d/skyconnect-obs" -ForegroundColor Yellow
    Write-Host "    Ajusta rango: Last 15 minutes | Refresh: 5s" -ForegroundColor Yellow
    Write-Host ""
    Start-Sleep -Seconds $seconds
}

New-Item -ItemType Directory -Force -Path $ResultsDir | Out-Null

# ─────────────────────────────────────────────────────────────
# FASE 1 — SIN REDIS (before)
# ─────────────────────────────────────────────────────────────
Write-Phase 'FASE 1/2 - Linea base SIN Redis [CACHE_ENABLED=false]'

$env:CACHE_ENABLED = "false"
Invoke-Expression "$Compose up -d --build backend"
Start-Sleep -Seconds 10

Write-Host "Preparando Grafana..." -ForegroundColor Green
Write-Host "  1. Abre http://localhost:3001 (admin/admin)"
Write-Host "  2. Dashboard: SkyConnect Airlines -> Observabilidad"
Write-Host "  3. Time range: Last 15 minutes"
Write-Pause "Prepara Grafana antes de iniciar la carga" 45

Write-Host "Iniciando Locust: 1000 usuarios, 5 minutos -> results/before" -ForegroundColor Green
$composeFile = Join-Path $PSScriptRoot "..\docker-compose.yml"
$locustBefore = Start-Job -ScriptBlock {
    param($File)
    docker compose -f $File run --rm locust `
        -f locustfile.py `
        --host=http://backend:8000 `
        --users 1000 `
        --spawn-rate 50 `
        --run-time 5m `
        --headless `
        --csv=results/before
} -ArgumentList $composeFile

Start-Sleep -Seconds 90
Write-Pause "CAPTURA 1 (sin Redis): latencia, P95, RPS, CPU y memoria durante la carga" 120

Start-Sleep -Seconds 150
Write-Pause "CAPTURA 2 (sin Redis): estado final de la prueba (ultimos minutos)" 90

Wait-Job -Job $locustBefore | Out-Null
Receive-Job -Job $locustBefore -ErrorAction SilentlyContinue | Out-Host
Remove-Job -Job $locustBefore -Force
Write-Host "Prueba BEFORE finalizada." -ForegroundColor Green

# ─────────────────────────────────────────────────────────────
# FASE 2 — CON REDIS (after)
# ─────────────────────────────────────────────────────────────
Write-Phase 'FASE 2/2 - Optimizado CON Redis [CACHE_ENABLED=true]'

$env:CACHE_ENABLED = "true"
Invoke-Expression "$Compose exec -T redis redis-cli FLUSHDB"
Invoke-Expression "$Compose up -d --build backend"
Start-Sleep -Seconds 10

Write-Pause "Prepara Grafana para la segunda prueba (con Redis)" 45

Write-Host "Iniciando Locust: 1000 usuarios, 5 minutos -> results/after" -ForegroundColor Green
$locustAfter = Start-Job -ScriptBlock {
    param($File)
    docker compose -f $File run --rm locust `
        -f locustfile.py `
        --host=http://backend:8000 `
        --users 1000 `
        --spawn-rate 50 `
        --run-time 5m `
        --headless `
        --csv=results/after
} -ArgumentList $composeFile

Start-Sleep -Seconds 90
Write-Pause "CAPTURA 3 (con Redis): latencia, P95, RPS, Cache Hit Ratio, CPU y memoria" 120

Start-Sleep -Seconds 150
Write-Pause "CAPTURA 4 (con Redis): estado final + Cache Hit Ratio alto" 90

Wait-Job -Job $locustAfter | Out-Null
Receive-Job -Job $locustAfter -ErrorAction SilentlyContinue | Out-Host
Remove-Job -Job $locustAfter -Force
Write-Host "Prueba AFTER finalizada." -ForegroundColor Green

# ─────────────────────────────────────────────────────────────
# Tabla comparativa
# ─────────────────────────────────────────────────────────────
Write-Phase "Generando tabla comparativa"
python "$PSScriptRoot\compare_results.py"

Write-Host ""
Write-Host "Listo. Archivos en locust/results/ y capturas guardadas por ti." -ForegroundColor Green
Write-Host "Sugerencia nombres: grafana-before-carga.png, grafana-after-cache-hit.png" -ForegroundColor Green
