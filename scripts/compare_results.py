#!/usr/bin/env python3
"""
Genera tabla comparativa Markdown desde resultados Locust (before vs after).

Uso:
  python scripts/compare_results.py
  python scripts/compare_results.py --before locust/results/before_stats.csv --after locust/results/after_stats.csv
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path


def load_endpoint_row(path: Path, endpoint: str) -> dict[str, str] | None:
    with path.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("Type") == "GET" and row.get("Name") == endpoint:
                return row
            if row.get("Name") == endpoint:
                return row
    return None


def load_aggregated(path: Path) -> dict[str, str] | None:
    with path.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("Name") == "Aggregated":
                return row
    return None


def as_float(value: str | None, default: float = 0.0) -> float:
    if not value:
        return default
    try:
        return float(value)
    except ValueError:
        return default


def improvement(before: float, after: float, lower_is_better: bool = True) -> str:
    if before == 0:
        return "N/A"
    delta = ((before - after) / before) * 100
    if not lower_is_better:
        delta = -delta
    sign = "+" if delta >= 0 else ""
    return f"{sign}{delta:.1f}%"


def fmt_num(value: float, suffix: str = "") -> str:
    if value == int(value):
        return f"{int(value)}{suffix}"
    return f"{value:.2f}{suffix}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Comparar resultados Locust before/after")
    parser.add_argument(
        "--before",
        default="locust/results/before_stats.csv",
        help="CSV Locust sin Redis (CACHE_ENABLED=false)",
    )
    parser.add_argument(
        "--after",
        default="locust/results/after_stats.csv",
        help="CSV Locust con Redis (CACHE_ENABLED=true)",
    )
    args = parser.parse_args()

    before_path = Path(args.before)
    after_path = Path(args.after)

    if not before_path.exists():
        raise SystemExit(f"No existe: {before_path}")
    if not after_path.exists():
        raise SystemExit(f"No existe: {after_path}")

    flights_before = load_endpoint_row(before_path, "/flights")
    flights_after = load_endpoint_row(after_path, "/flights")
    agg_before = load_aggregated(before_path)
    agg_after = load_aggregated(after_path)

    if not flights_before or not flights_after:
        raise SystemExit("No se encontró la fila GET /flights en los CSV.")

    rows = [
        (
            "Latencia media GET /flights",
            as_float(flights_before.get("Average Response Time")),
            as_float(flights_after.get("Average Response Time")),
            "ms",
            True,
        ),
        (
            "Latencia P95 GET /flights",
            as_float(flights_before.get("95%")),
            as_float(flights_after.get("95%")),
            "ms",
            True,
        ),
        (
            "RPS GET /flights",
            as_float(flights_before.get("Requests/s")),
            as_float(flights_after.get("Requests/s")),
            " req/s",
            False,
        ),
        (
            "RPS total (Aggregated)",
            as_float((agg_before or {}).get("Requests/s")),
            as_float((agg_after or {}).get("Requests/s")),
            " req/s",
            False,
        ),
        (
            "Errores GET /flights",
            as_float(flights_before.get("Failure Count")),
            as_float(flights_after.get("Failure Count")),
            "",
            True,
        ),
        (
            "Peticiones GET /flights",
            as_float(flights_before.get("Request Count")),
            as_float(flights_after.get("Request Count")),
            "",
            False,
        ),
    ]

    print("## Tabla comparativa: sin Redis vs con Redis\n")
    print("| Métrica | Sin Redis (before) | Con Redis (after) | Mejora |")
    print("|---------|-------------------:|------------------:|-------:|")

    for label, before_val, after_val, suffix, lower_is_better in rows:
        print(
            f"| {label} "
            f"| {fmt_num(before_val, suffix)} "
            f"| {fmt_num(after_val, suffix)} "
            f"| {improvement(before_val, after_val, lower_is_better)} |"
        )

    print("\n> **CPU, memoria y Cache Hit Ratio:** capturar desde Grafana durante cada prueba.")
    print("> Sin Redis el Cache Hit Ratio es 0 % (caché deshabilitada con `CACHE_ENABLED=false`).")


if __name__ == "__main__":
    main()
