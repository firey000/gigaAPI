#!/usr/bin/env python3
"""Дополнительный эксперимент: принудительное использование пространственного
R-tree индекса в geo-варианте DuckDB (и B-tree в nogeo).

DuckDB по умолчанию сам решает, использовать ли индекс, исходя из настроек
index_scan_max_count (=2048) и index_scan_percentage (=0.001). На таблице в 50 000
строк оптимизатор часто выбирает последовательное сканирование. Чтобы показать
работу R-tree на запросах радиуса/bbox, в этом эксперименте пороги подняты
(index_scan_max_count=100000, index_scan_percentage=1.0) — план и время
сохраняются в results/forced_index.csv.
"""
from __future__ import annotations

import csv
import json
import re
import statistics
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
QDIR = ROOT / "queries"
RES = ROOT / "results"
PLANS = RES / "plans"

# (query_id, файл, набор параметров-ключей)
CASES = [
    ("Q01", "q01_radius_50km.sql", ["lon", "lat", "radius_m", "radius_deg", "xmin", "ymin", "xmax", "ymax"]),
    ("Q01_100km", "q01_radius_50km.sql", ["lon", "lat", "radius_m", "radius_deg", "xmin", "ymin", "xmax", "ymax"]),
    ("Q03", "q03_bbox.sql", ["xmin", "ymin", "xmax", "ymax"]),
    ("Q05", "q05_aggregate_radius.sql", ["lon", "lat", "radius_m", "radius_deg", "xmin", "ymin", "xmax", "ymax"]),
    ("Q09", "q09_municipalities.sql", []),
    ("Q10", "q10_combo.sql", ["lon", "lat", "radius_m", "radius_deg", "xmin", "ymin", "xmax", "ymax",
                              "faction_id", "type_id", "limit_n"]),
]


def build_params() -> dict:
    import math
    p = json.loads((QDIR / "params.json").read_text(encoding="utf-8"))

    def circle(km):
        dlat = km / 111.195
        dlon = km / (111.195 * math.cos(math.radians(p["lat"] + dlat)))
        return dlat, dlon, math.hypot(dlat, dlon)

    d50, d100 = circle(p["radius_km"]), circle(p["radius_large_km"])
    p50 = {**p, "radius_m": p["radius_km"] * 1000, "radius_deg": d50[2],
           "xmin": p["lon"] - d50[1], "xmax": p["lon"] + d50[1],
           "ymin": p["lat"] - d50[0], "ymax": p["lat"] + d50[0]}
    p100 = {**p, "radius_m": p["radius_large_km"] * 1000, "radius_deg": d100[2],
            "xmin": p["lon"] - d100[1], "xmax": p["lon"] + d100[1],
            "ymin": p["lat"] - d100[0], "ymax": p["lat"] + d100[0]}
    return {"Q01": p50, "Q01_100km": p100, "Q03": p["bbox_geo"], "Q05": p50,
            "Q09": {}, "Q10": p50}


def main():
    params = build_params()
    common = {"lon": params["Q01"]["lon"], "lat": params["Q01"]["lat"], "faction_id": 1,
              "type_id": 4, "limit_n": 20, "top_n": 10}
    rows = []
    for variant in ("geo", "nogeo"):
        con = duckdb.connect(str(ROOT / "db" / f"wh40k_{variant}.duckdb"), read_only=True)
        if variant == "geo":
            con.execute("LOAD spatial")
            con.execute("SET geometry_always_xy = true")
        con.execute("SET index_scan_max_count = 100000")
        con.execute("SET index_scan_percentage = 1.0")
        for qid, fname, keys in CASES:
            sql = (QDIR / variant / fname).read_text(encoding="utf-8")
            p = {**common, **params[qid]}
            used = set(re.findall(r"\$([A-Za-z_][A-Za-z0-9_]*)", sql))
            p = {k: p[k] for k in keys if k in used}
            plan_txt = con.execute("EXPLAIN " + sql, p).fetchall()[0][1]
            plan_file = PLANS / variant / f"{qid}_forced_explain.txt"
            plan_file.write_text(plan_txt, encoding="utf-8")
            analyze_txt = con.execute("EXPLAIN ANALYZE " + sql, p).fetchall()[0][1]
            (PLANS / variant / f"{qid}_forced_explain_analyze.txt").write_text(analyze_txt, encoding="utf-8")
            res = con.execute(sql, p).fetchall()
            for _ in range(2):
                con.execute(sql, p).fetchall()
            times = []
            for r in range(1, 6):
                t0 = time.perf_counter()
                con.execute(sql, p).fetchall()
                dt = (time.perf_counter() - t0) * 1000
                times.append(dt)
                rows.append({"query_id": qid, "variant": variant, "run": r, "time_ms": round(dt, 3),
                             "rows": len(res), "plan_file": str(plan_file.relative_to(ROOT))})
            print(f"[forced] {qid:10s} {variant:6s} rows={len(res):6d} median={statistics.median(times):8.2f} ms "
                  f"plan={'index' if 'Index' in plan_txt else 'no-index'}")
        con.close()
    with open(RES / "forced_index.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["query_id", "variant", "run", "time_ms", "rows", "plan_file"])
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
