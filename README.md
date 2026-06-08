# SkyConnect Airlines — Sistema Base (Hito 3)

Sistema base para el Hito 3 del curso Ingeniería de Software.
El objetivo es analizar, medir y optimizar el rendimiento bajo alta concurrencia
implementando Redis como capa de caché, Prometheus y Grafana como observabilidad.

## Requisitos

- Docker Desktop ≥ 4.x
- Docker Compose v2

## Levantar el entorno

```bash
docker compose up --build
```

| Servicio    | URL                          |
|-------------|------------------------------|
| Frontend    | http://localhost:3000        |
| Backend API | http://localhost:8000        |
| API Docs    | http://localhost:8000/docs   |
| Locust      | http://localhost:8089        |
| Prometheus  | http://localhost:9090        |
| Grafana     | http://localhost:3001 (admin/admin) |
| cAdvisor    | http://localhost:8080        |

Dashboard Grafana: **SkyConnect Airlines → SkyConnect Airlines — Observabilidad**

## Pruebas comparativas (sin Redis vs con Redis)

### 1. Línea base — sin caché (`before`)

```bash
mkdir -p locust/results

# Deshabilitar Redis en el backend (simula sistema original)
CACHE_ENABLED=false docker compose up -d --build backend

docker compose run --rm locust \
  -f locustfile.py \
  --host=http://backend:8000 \
  --users 1000 \
  --spawn-rate 50 \
  --run-time 5m \
  --headless \
  --csv=results/before
```

Durante la prueba, capturar pantallas de Grafana (CPU, memoria, latencia).

### 2. Optimizado — con Redis (`after`)

```bash
# Rehabilitar caché
CACHE_ENABLED=true docker compose up -d --build backend

# Vaciar caché previa (opcional, para medir miss inicial limpio)
docker compose exec redis redis-cli FLUSHDB

docker compose run --rm locust \
  -f locustfile.py \
  --host=http://backend:8000 \
  --users 1000 \
  --spawn-rate 50 \
  --run-time 5m \
  --headless \
  --csv=results/after
```

### 3. Generar tabla comparativa

```bash
python scripts/compare_results.py
```

Salida Markdown con latencia media, P95, RPS y errores de `/flights`.

## Métricas de observabilidad (Prometheus + Grafana)

| Métrica | Origen |
|---------|--------|
| Latencia media `/flights` | `http_request_duration_seconds` (backend) |
| Latencia P95 | Histograma `http_request_duration_seconds` |
| RPS | `http_requests_total` |
| CPU por contenedor | cAdvisor → `container_cpu_usage_seconds_total` |
| Memoria por contenedor | cAdvisor → `container_memory_usage_bytes` |
| Cache Hit Ratio | `cache_hits_total / (cache_hits_total + cache_misses_total)` |

Endpoint de métricas del backend: http://localhost:8000/metrics

## Estructura del proyecto

```
skyconnect/
  backend/          FastAPI + SQLAlchemy + Redis
  frontend/         React + Vite + Bootstrap
  db/
    init.sql        Esquema + seed (3 aviones, 8 rutas, 200 vuelos, 500 reservas)
  locust/
    locustfile.py   Script de pruebas de carga
    results/        Resultados CSV de Locust (before / after)
  monitoring/
    prometheus/     prometheus.yml
    grafana/        Provisioning + dashboard JSON
  scripts/
    compare_results.py  Tabla comparativa before/after
  docker-compose.yml
```

## Endpoint crítico a optimizar

```
GET /flights
```

Ejecuta un JOIN sobre `flights`, `routes`, `aircraft` y `bookings` para calcular
asientos disponibles. Con Redis, el resultado se cachea 60 s en la clave
`skyconnect:flights:all`.

## Variables de entorno del backend

| Variable | Default | Descripción |
|----------|---------|-------------|
| `CACHE_ENABLED` | `true` | `false` desactiva Redis (prueba baseline) |
| `CACHE_TTL_FLIGHTS` | `60` | TTL en segundos para `/flights` |
| `CACHE_TTL_ROUTES` | `300` | TTL para `/routes` |
| `CACHE_TTL_AIRCRAFT` | `300` | TTL para `/aircraft` |

## Datos precargados

| Tabla     | Registros |
|-----------|-----------|
| aircraft  | 3         |
| routes    | 8         |
| flights   | 200       |
| bookings  | ~500      |

---

> **Instrucciones completas** en el documento `hito3.tex` / `hito3.pdf`.
