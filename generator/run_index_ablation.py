#!/usr/bin/env python3
"""Ablation-эксперимент: geo-БД с R-tree индексом и без него (индекс удалён).

Цель — отделить эффект пространственного индекса от эффекта типа данных.
Копия db/wh40k_geo.duckdb сохраняется во временный файл, из неё удаляются
пространственные индексы (RTREE), после чего те же запросы выполняются заново.
Результат: results/index_ablation.csv.
"""
from __future__ import annotations

import csv
import json
import math
import re
import shutil
import statistics
import tempfile
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
QDIR = ROOT / "queries"
RES = ROOT / "results"

CASES = [
    ("Q01", "q01_radius_50km.sql"),
    ("Q03", "q03_bbox.sql"),
    ("Q05", "q05_aggregate_radius.sql"),
    ("Q09", "q09_municipalities.sql"),
]


def build_params() -> dict:
    p = json.loads((QDIR / "params.json").read_text(encoding="utf-8"))
    dlat = p["radius_km"] / 111.195
    dlon = p["radius_km"] / (111.195 * math.cos(math.radians(p["lat"] + dlat)))
    dr = math.hypot(dlat, dlon)
    common = {"lon": p["lon"], "lat": p["lat"], "faction_id": 1, "type_id": 4,
              "radius_m": p["radius_km"] * 1000, "radius_deg": dr,
              "xmin": p["lon"] - dlon, "xmax": p["lon"] + dlon,
              "ymin": p["lat"] - dlat, "ymax": p["lat"] + dlat, "top_n": 10}
    return {**common, **p["bbox_geo"]}


def main():
    params = build_params()
    tmpdir = Path(tempfile.mkdtemp())
    with_idx = ROOT / "db" / "wh40k_geo.duckdb"
    no_idx = tmpdir / "wh40k_geo_nor-tree.duckdb"
    shutil.copy(with_idx, no_idx)
    con = duckdb.connect(str(no_idx))
    con.execute("LOAD spatial")
    con.execute("SET geometry_always_xy = true")
    # удаляем ВСЕ индексы с таблицы record и municipality, чтобы получить честный
    # baseline «geo-тип данных без индексов»
    idx_list = con.execute(
        "SELECT index_name, table_name FROM duckdb_indexes() WHERE table_name IN ('record','municipality','place')"
    ).fetchall()
    for name, _tbl in idx_list:
        con.execute(f'DROP INDEX "{name}"')
    print("dropped indexes:", [n for n, _ in idx_list])
    con.execute("CHECKPOINT")
    con.close()

    rows = []
    for label, path in (("with_rtree", with_idx), ("without_rtree", no_idx)):
        con = duckdb.connect(str(path), read_only=True)
        con.execute("LOAD spatial")
        con.execute("SET geometry_always_xy = true")
        for qid, fname in CASES:
            sql = (QDIR / "geo" / fname).read_text(encoding="utf-8")
            used = set(re.findall(r"\$([A-Za-z_][A-Za-z0-9_]*)", sql))
            p = {k: params[k] for k in used}
            plan = con.execute("EXPLAIN " + sql, p).fetchall()[0][1]
            # в плане DuckDB индекс может обозначаться либо строкой "Index: <имя>"
            # (Rtree Index Scan), либо "Table Index: <n>" (CTE/subquery scan)
            m = [x for x in re.findall(r"Index:\s+(\S+)", plan) if x not in ("0",)]
            has_idx = bool(m)
            idx_used = ";".join(sorted(set(m)))
            res = con.execute(sql, p).fetchall()
            for _ in range(2):
                con.execute(sql, p).fetchall()
            times = []
            for r in range(1, 6):
                t0 = time.perf_counter()
                con.execute(sql, p).fetchall()
                dt = (time.perf_counter() - t0) * 1000
                times.append(dt)
                rows.append({"query_id": qid, "config": label, "run": r, "time_ms": round(dt, 3),
                             "rows": len(res), "plan_uses_index": has_idx, "index_name": idx_used})
            print(f"{label:14s} {qid:4s} rows={len(res):6d} median={statistics.median(times):8.2f} ms "
                  f"index_in_plan={has_idx}")
        con.close()

    with open(RES / "index_ablation.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["query_id", "config", "run", "time_ms", "rows",
                                          "plan_uses_index", "index_name"])
        w.writeheader()
        w.writerows(rows)
    shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    main()
