#!/usr/bin/env python3
"""Генерация вспомогательного справочника муниципалитетов Республики Коми.

Датасет не содержит полигонов муниципалитетов, поэтому для запроса №9
(пространственный join с полигонами) строятся синтетические полигоны:
диаграмма Вороного по 26 населённым пунктам, обрезанная по bounds датасета.
У каждого муниципалитета дополнительно считаются bbox-границы (для варианта
nogeo, где полигоны не используются).

Выход: data/municipalities.csv
  id, name, lat_min, lat_max, lon_min, lon_max, wkt
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from shapely.geometry import MultiPoint, MultiPolygon, Polygon, box
from shapely.ops import voronoi_diagram

ROOT = Path(__file__).resolve().parent.parent
XML = ROOT / "data" / "source_dataset.xml"
OUT = ROOT / "data" / "municipalities.csv"


def main():
    stats = json.loads((ROOT / "data" / "generation_stats.json").read_text(encoding="utf-8"))
    bounds = stats["bounds"]
    import csv
    with open(ROOT / "data" / "tables" / "place.csv", newline="", encoding="utf-8") as f:
        places = [(r["name"], float(r["lat"]), float(r["lon"]), int(r["id"])) for r in csv.DictReader(f)]

    frame = box(bounds["minlon"] - 1, bounds["minlat"] - 1, bounds["maxlon"] + 1, bounds["maxlat"] + 1)
    region = box(bounds["minlon"], bounds["minlat"], bounds["maxlon"], bounds["maxlat"])
    pts = [(lon, lat) for _, lat, lon, _ in places]
    vd = voronoi_diagram(MultiPoint(pts), envelope=frame)
    cells = {}
    for geom in vd.geoms:
        c = geom.representative_point()
        best = min(pts, key=lambda p: (p[0] - c.x) ** 2 + (p[1] - c.y) ** 2)
        cells[best] = geom.intersection(frame)

    rows = []
    for name, lat, lon, pid in places:
        cell = cells[(lon, lat)].intersection(region)
        if isinstance(cell, MultiPolygon):
            cell = max(cell.geoms, key=lambda g: g.area)
        if not isinstance(cell, Polygon) or cell.is_empty:
            continue
        cell = cell.buffer(0)
        minx, miny, maxx, maxy = cell.bounds
        rows.append({"id": pid, "name": name,
                     "lat_min": round(miny, 6), "lat_max": round(maxy, 6),
                     "lon_min": round(minx, 6), "lon_max": round(maxx, 6),
                     "wkt": cell.wkt})

    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "name", "lat_min", "lat_max", "lon_min", "lon_max", "wkt"])
        w.writeheader(); w.writerows(rows)
    print(json.dumps({"municipalities": len(rows), "out": str(OUT), "bounds": bounds}, ensure_ascii=False))


if __name__ == "__main__":
    main()
