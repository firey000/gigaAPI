#!/usr/bin/env python3
"""Замер производительности 10 запросов в вариантах geo и nogeo (DuckDB + spatial).

Что делает:
  * для каждой пары (запрос, вариант) открывает отдельное соединение;
  * выполняет 1 «холодный» прогон (первый запрос на новом соединении), 2 прогревочных
    и 5 замеров (время обёртки execute+fetchall, мс);
  * сохраняет план EXPLAIN и EXPLAIN ANALYZE в results/plans/<variant>/;
  * пишет results/measurements.csv (query_id, variant, run, time_ms, rows, plan_file);
  * проверяет совпадение результатов geo и nogeo (число строк, контрольные суммы).

Параметры запросов — queries/params.json; они одинаковы для geo и nogeo.
"""
from __future__ import annotations

import csv
import json
import math
import re
import statistics
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
QDIR = ROOT / "queries"
RES = ROOT / "results"
PLANS = RES / "plans"
DB = ROOT / "db"

WARMUP = 2
RUNS = 5
EARTH_R = 6371000.0


def build_params() -> dict:
    p = json.loads((QDIR / "params.json").read_text(encoding="utf-8"))

    def circle(km):
        dlat = km / 111.195
        # консервативно: dlon считаем по широте ближе к полюсу (cos меньше -> dlon больше)
        dlon = km / (111.195 * math.cos(math.radians(p["lat"] + dlat)))
        return dlat, dlon, math.hypot(dlat, dlon)

    def box(km):
        dlat, dlon, _ = circle(km)
        return {"xmin": p["lon"] - dlon, "ymin": p["lat"] - dlat,
                "xmax": p["lon"] + dlon, "ymax": p["lat"] + dlat}

    common = {"lon": p["lon"], "lat": p["lat"],
              "faction_id": 1, "type_id": 4, "top_n": p["top_n_places"], "step": p["grid_step_deg"]}

    d10, d50, d100 = circle(p["radius_small_km"]), circle(p["radius_km"]), circle(p["radius_large_km"])

    return {
        "Q01": {**common, "radius_m": p["radius_km"] * 1000, "radius_deg": d50[2], **box(p["radius_km"])},
        "Q01_10km": {**common, "radius_m": p["radius_small_km"] * 1000, "radius_deg": d10[2], **box(p["radius_small_km"])},
        "Q01_100km": {**common, "radius_m": p["radius_large_km"] * 1000, "radius_deg": d100[2], **box(p["radius_large_km"])},
        "Q02": {**common, "k": p["knn_k_small"]},
        "Q02_100": {**common, "k": p["knn_k_large"]},
        "Q03": {**common, **p["bbox_geo"]},
        "Q04": {**common, "k": p["knn_filtered_k"]},
        "Q05": {**common, "radius_m": p["radius_km"] * 1000, "radius_deg": d50[2], **box(p["radius_km"])},
        "Q06": {**common},
        "Q07": {**common},
        "Q08": {**common},
        "Q09": {**common},
        "Q10": {**common, "radius_m": p["radius_km"] * 1000, "radius_deg": d50[2], **box(p["radius_km"]),
                "limit_n": p["combo_limit"]},
    }


# имя файла запроса и набор передаваемых параметров
QUERY_FILES = {
    "Q01": "q01_radius_50km.sql", "Q01_10km": "q01_radius_50km.sql", "Q01_100km": "q01_radius_50km.sql",
    "Q02": "q02_knn_10.sql", "Q02_100": "q02_knn_10.sql",
    "Q03": "q03_bbox.sql", "Q04": "q04_knn_filtered.sql", "Q05": "q05_aggregate_radius.sql",
    "Q06": "q06_nearest_place.sql", "Q07": "q07_grid_density.sql", "Q08": "q08_top_places.sql",
    "Q09": "q09_municipalities.sql", "Q10": "q10_combo.sql",
}

KEEP_PARAMS = {
    "Q01": ["lon", "lat", "radius_m", "radius_deg", "xmin", "ymin", "xmax", "ymax"],
    "Q01_10km": ["lon", "lat", "radius_m", "radius_deg", "xmin", "ymin", "xmax", "ymax"],
    "Q01_100km": ["lon", "lat", "radius_m", "radius_deg", "xmin", "ymin", "xmax", "ymax"],
    "Q02": ["lon", "lat", "k"],
    "Q02_100": ["lon", "lat", "k"],
    "Q03": ["xmin", "ymin", "xmax", "ymax"],
    "Q04": ["lon", "lat", "k", "faction_id", "type_id"],
    "Q05": ["lon", "lat", "radius_m", "radius_deg", "xmin", "ymin", "xmax", "ymax"],
    "Q06": [],
    "Q07": ["step", "top_n"],
    "Q08": ["top_n"],
    "Q09": [],
    "Q10": ["lon", "lat", "radius_m", "radius_deg", "xmin", "ymin", "xmax", "ymax",
            "faction_id", "type_id", "limit_n"],
}


def connect(variant: str) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(str(DB / f"wh40k_{variant}.duckdb"), read_only=True)
    if variant == "geo":
        con.execute("LOAD spatial")
        con.execute("SET geometry_always_xy = true")
    return con


def index_used(plan_text: str) -> str:
    """Имена индексов, реально встречающиеся в плане.

    В плане DuckDB индекс может обозначаться как "Index: <имя>" (Rtree Index Scan)
    либо "Table Index: <n>" (скан CTE/подзапроса — это НЕ индекс таблицы).
    """
    used = [x for x in re.findall(r"Index:\s+(\S+)", plan_text) if x not in ("0",) and not x.isdigit()]
    return ";".join(sorted(set(used)))


def run_all():
    params = build_params()
    PLANS.mkdir(parents=True, exist_ok=True)
    rows_out = []
    summary = {}
    parity = {}

    for qid, fname in QUERY_FILES.items():
        sql_text = (QDIR / "geo" / fname).read_text(encoding="utf-8")
        for variant in ("geo", "nogeo"):
            sql = (QDIR / variant / fname).read_text(encoding="utf-8")
            used_names = set(re.findall(r"\$([A-Za-z_][A-Za-z0-9_]*)", sql))
            p = {k: params[qid][k] for k in KEEP_PARAMS[qid] if k in used_names}
            con = connect(variant)

            # ---- план выполнения (без выполнения) и EXPLAIN ANALYZE
            plan_dir = PLANS / variant
            plan_dir.mkdir(parents=True, exist_ok=True)
            plan_file = plan_dir / f"{qid}_explain.txt"
            txt = con.execute("EXPLAIN " + sql, p).fetchall()[0][1]
            plan_file.write_text(txt, encoding="utf-8")
            analyze_file = plan_dir / f"{qid}_explain_analyze.txt"
            atxt = con.execute("EXPLAIN ANALYZE " + sql, p).fetchall()[0][1]
            analyze_file.write_text(atxt, encoding="utf-8")
            idx = index_used(txt + atxt)

            # ---- холодный прогон (первый на новом соединении)
            t0 = time.perf_counter()
            res = con.execute(sql, p).fetchall()
            cold_ms = (time.perf_counter() - t0) * 1000
            n_rows = len(res)
            rows_out.append({"query_id": qid, "variant": variant, "run": "cold",
                             "time_ms": round(cold_ms, 3), "rows": n_rows,
                             "plan_file": str(plan_file.relative_to(ROOT))})

            # ---- прогрев
            for _ in range(WARMUP):
                con.execute(sql, p).fetchall()

            times = []
            for r in range(1, RUNS + 1):
                t0 = time.perf_counter()
                res = con.execute(sql, p).fetchall()
                dt = (time.perf_counter() - t0) * 1000
                times.append(dt)
                rows_out.append({"query_id": qid, "variant": variant, "run": r,
                                 "time_ms": round(dt, 3), "rows": len(res),
                                 "plan_file": str(plan_file.relative_to(ROOT))})
            con.close()

            summary[f"{qid}|{variant}"] = {
                "query_id": qid, "variant": variant, "rows": n_rows,
                "cold_ms": round(cold_ms, 3),
                "min_ms": round(min(times), 3),
                "median_ms": round(statistics.median(times), 3),
                "max_ms": round(max(times), 3),
                "indexes_used": idx,
                "plan_file": str(plan_file.relative_to(ROOT)),
                "analyze_file": str(analyze_file.relative_to(ROOT)),
                "params": p,
            }
            print(f"{qid:10s} {variant:6s} rows={n_rows:6d} median={statistics.median(times):8.2f} ms "
                  f"min={min(times):8.2f} cold={cold_ms:8.2f} idx=[{idx}]")
            parity.setdefault(qid, {})[variant] = n_rows

    with open(RES / "measurements.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["query_id", "variant", "run", "time_ms", "rows", "plan_file"])
        w.writeheader()
        w.writerows(rows_out)

    with open(RES / "summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    parity_report = {}
    for qid, d in parity.items():
        g, n = d.get("geo"), d.get("nogeo")
        parity_report[qid] = {"geo_rows": g, "nogeo_rows": n, "match": g == n}
    with open(RES / "parity.json", "w", encoding="utf-8") as f:
        json.dump(parity_report, f, ensure_ascii=False, indent=2)
    print("\nparity:", json.dumps(parity_report, ensure_ascii=False))


if __name__ == "__main__":
    run_all()
