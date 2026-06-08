"""
Capa de caché Redis para SkyConnect Airlines.

Estrategia de invalidación (sistema base de solo lectura):
  - TTL por endpoint según volatilidad del dato.
  - Invalidación explícita vía invalidate() cuando se modifiquen datos
    (reservas, vuelos, rutas o aeronaves).
  - Si Redis no está disponible, se degrada a consulta directa a PostgreSQL.
"""

import json
import logging
import os
from typing import Any, Callable

import redis
from prometheus_client import Counter

logger = logging.getLogger("skyconnect.cache")

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
CACHE_ENABLED = os.getenv("CACHE_ENABLED", "true").lower() in ("1", "true", "yes")

CACHE_KEY_FLIGHTS = "skyconnect:flights:all"
CACHE_KEY_ROUTES = "skyconnect:routes:all"
CACHE_KEY_AIRCRAFT = "skyconnect:aircraft:all"

TTL_FLIGHTS = int(os.getenv("CACHE_TTL_FLIGHTS", "60"))
TTL_ROUTES = int(os.getenv("CACHE_TTL_ROUTES", "300"))
TTL_AIRCRAFT = int(os.getenv("CACHE_TTL_AIRCRAFT", "300"))

cache_hits_total = Counter(
    "cache_hits_total",
    "Total de aciertos de caché",
    ["endpoint"],
)
cache_misses_total = Counter(
    "cache_misses_total",
    "Total de fallos de caché",
    ["endpoint"],
)

_client: redis.Redis | None = None


def get_redis() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.from_url(REDIS_URL, decode_responses=True)
    return _client


def get_cached_list(
    endpoint: str,
    cache_key: str,
    ttl: int,
    fetch_fn: Callable[[], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    """
    Cache-aside: consulta Redis; en miss ejecuta fetch_fn, persiste y retorna.
    Con CACHE_ENABLED=false se omite Redis (línea base sin caché).
    """
    if not CACHE_ENABLED:
        return fetch_fn()

    try:
        cached = get_redis().get(cache_key)
        if cached is not None:
            cache_hits_total.labels(endpoint=endpoint).inc()
            return json.loads(cached)
    except redis.RedisError as exc:
        logger.warning("Redis no disponible (%s); consultando PostgreSQL.", exc)
        return fetch_fn()

    cache_misses_total.labels(endpoint=endpoint).inc()
    data = fetch_fn()

    try:
        get_redis().setex(cache_key, ttl, json.dumps(data, default=str))
    except redis.RedisError as exc:
        logger.warning("No se pudo escribir en Redis (%s).", exc)

    return data


def invalidate(*cache_keys: str) -> int:
    """Elimina claves de caché. Retorna la cantidad de claves eliminadas."""
    if not cache_keys:
        return 0
    try:
        return get_redis().delete(*cache_keys)
    except redis.RedisError as exc:
        logger.warning("No se pudo invalidar caché (%s).", exc)
        return 0


def invalidate_all() -> int:
    """Invalida todas las claves de caché de la API."""
    return invalidate(CACHE_KEY_FLIGHTS, CACHE_KEY_ROUTES, CACHE_KEY_AIRCRAFT)
