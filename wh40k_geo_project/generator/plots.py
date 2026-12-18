#!/usr/bin/env python3
"""Построение графиков для отчёта (results/figures/*.png):
  * fig1_er.png      — ER-диаграмма (3НФ)
  * fig2_times.png   — сравнение медианных времён geo vs nogeo (log scale)
  * fig3_map.png     — карта распределения записей по НП (гео-вариант)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / "results" / "figures"
FIG.mkdir(parents=True, exist_ok=True)


def er_diagram():
    stats = json.loads((ROOT / "data" / "generation_stats.json").read_text(encoding="utf-8"))
    rc = stats["reference_counts"]
    b = stats["bounds"]
    fig, ax = plt.subplots(figsize=(13, 8.2))
    ax.set_xlim(0, 132); ax.set_ylim(0, 90); ax.axis("off")

    def box(x, y, w, h, title, lines, color="#e8f0fe", edge="#3b6fb6"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.5,rounding_size=1.0",
                                    linewidth=1.4, edgecolor=edge, facecolor=color, zorder=2))
        ax.text(x + w / 2, y + h - 1.4, title, ha="center", va="top", fontsize=10,
                fontweight="bold", zorder=3)
        for i, ln in enumerate(lines):
            ax.text(x + 1.1, y + h - 4.0 - i * 2.35, ln, ha="left", va="top", fontsize=7.2,
                    family="DejaVu Sans Mono", zorder=3)

    def rel(p1, p2, label="N:1", lx=0, ly=0):
        ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>,head_length=5,head_width=3",
                                     linewidth=1.15, color="#555", zorder=1,
                                     shrinkA=0, shrinkB=0))
        mx, my = (p1[0] + p2[0]) / 2 + lx, (p1[1] + p2[1]) / 2 + ly
        ax.text(mx, my, label, fontsize=7, ha="center", va="center", color="#333",
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.9), zorder=4)

    # ---- ряд 1: справочники сверху
    box(4, 66, 30, 15, f"place ({rc['place']})", [
        "PK id INTEGER",
        "name UNIQUE NOT NULL",
        f"lat DOUBLE CHECK {b['minlat']:.3f}–{b['maxlat']:.3f}",
        f"lon DOUBLE CHECK {b['minlon']:.3f}–{b['maxlon']:.3f}",
        "geom GEOMETRY  [geo only]",
    ], color="#e6f4ea", edge="#3a8a55")
    box(38, 66, 28, 15, f"record_type ({rc['record_type']})", ["PK id INTEGER", "name UNIQUE NOT NULL"])
    box(70, 66, 28, 15, f"race ({rc['race']})", ["PK id INTEGER", "name UNIQUE NOT NULL"])
    box(102, 66, 27, 15, f"rank ({rc['rank']})", ["PK id INTEGER", "name UNIQUE NOT NULL"])

    # ---- ряд 2: центральная таблица record + faction + image
    box(4, 38, 30, 15, f"faction ({rc['faction']})", [
        "PK id INTEGER",
        "name UNIQUE NOT NULL",
        "full_name NOT NULL",
        "FK parent_id → faction.id",
    ])
    box(40, 36, 50, 22, "record (50 000)", [
        "PK id VARCHAR (source / WH-GEN-00261…)",
        "source_id VARCHAR (original XML ID)",
        "FK type_id → record_type.id",
        "FK place_id → place.id",
        "FK faction_id → faction.id  (NULL)",
        "FK race_id → race.id  (NULL)",
        "FK rank_id → rank.id  (NULL)",
        "FK image_id → image.id  (NULL)",
    ], color="#dbe7ff")
    box(97, 38, 32, 15, "image (50 000)", [
        "PK id INTEGER",
        "filename UNIQUE NOT NULL",
        "source_url NOT NULL",
    ])

    # ---- ряд 3: ассоциативные таблицы и equipment, municipality
    box(4, 6, 32, 14, "record_faction", [
        "PK record_id  → record.id",
        "PK faction_id → faction.id",
    ], color="#fff4d6", edge="#a8862f")
    box(42, 6, 32, 14, "record_equipment", [
        "PK record_id    → record.id",
        "PK equipment_id → equipment.id",
    ], color="#fff4d6", edge="#a8862f")
    box(80, 6, 24, 14, f"equipment ({rc['equipment']})", ["PK id INTEGER", "name UNIQUE NOT NULL"])
    box(107, 6, 22, 14, f"municipality ({stats['places_total']})", [
        "PK id INTEGER", "name UNIQUE",
        "geom GEOMETRY [geo]",
        "lat/lon_min/max [nogeo]",
    ], color="#fdecea", edge="#b3563b")

    # ---- связи: ребёнок → родитель
    rel((45, 55), (24, 66), "N:1", -3, 0)         # record → place
    rel((53, 55), (52, 66), "N:1", 2.5, -0.5)     # record → record_type
    rel((67, 55), (82, 66), "N:1", 2.5, -0.5)     # record → race
    rel((82, 55), (114, 66), "N:1", 3, -1)        # record → rank
    rel((40, 45), (34, 45), "N:1", 0, 1.5)        # record → faction
    rel((90, 45), (97, 45), "N:1", 0, 1.5)        # record → image
    rel((60, 36), (60, 20), "1:N", 2.5, 0)        # record → record_equipment
    rel((46, 36), (26, 20), "1:N", -2, 1)         # record → record_faction
    rel((20, 20), (20, 38), "N:1", 3.2, 0)        # record_faction → faction
    rel((74, 13), (80, 13), "N:1", 0, 1.5)        # record_equipment → equipment
    rel((86, 36), (118, 20), "N:1", 3, 0)         # record → municipality
    

    ax.text(66, 86, "ER-диаграмма (3НФ): Warhammer 40,000 / Республика Коми — DuckDB + spatial",
            ha="center", fontsize=12.5, fontweight="bold")
    ax.text(66, 1, "Стрелки направлены от дочерней таблицы к родительской (N:1). "
                   "faction.parent_id — самоссылающийся FK (иерархия фракций).",
            ha="center", fontsize=8, color="#555")
    fig.tight_layout()
    fig.savefig(FIG / "fig1_er.png", dpi=170, bbox_inches="tight")
    plt.close(fig)


def times_chart():
    s = json.loads((ROOT / "results" / "summary.json").read_text(encoding="utf-8"))
    order = ["Q01", "Q01_10km", "Q01_100km", "Q02", "Q02_100", "Q03", "Q04", "Q05", "Q06", "Q07",
             "Q08", "Q09", "Q10"]
    labels = ["Q01\n50км", "Q01\n10км", "Q01\n100км", "Q02\nk=10", "Q02\nk=100", "Q03\nbbox",
              "Q04\nKNN", "Q05\nагрег.", "Q06\nНП", "Q07\nсетка", "Q08\ntop", "Q09\nмуниц.", "Q10\nкомбо"]
    g = [s[f"{q}|geo"]["median_ms"] for q in order]
    n = [s[f"{q}|nogeo"]["median_ms"] for q in order]
    x = range(len(order))
    fig, ax = plt.subplots(figsize=(12.5, 5.2))
    w = 0.38
    b1 = ax.bar([i - w / 2 for i in x], g, w, label="geo (GEOMETRY + R-tree)", color="#3b6fb6")
    b2 = ax.bar([i + w / 2 for i in x], n, w, label="nogeo (DOUBLE lat/lon + B-tree)", color="#d98c3f")
    ax.set_yscale("log")
    ax.set_ylabel("медианное время, мс (лог. шкала)")
    ax.set_xticks(list(x)); ax.set_xticklabels(labels, fontsize=8.5)
    ax.set_title("Медианное время выполнения запросов: geo vs nogeo (DuckDB 2.0.1, 50 000 записей)")
    for bars in (b1, b2):
        for b in bars:
            h = b.get_height()
            ax.text(b.get_x() + b.get_width() / 2, h * 1.12, f"{h:.0f}" if h >= 10 else f"{h:.1f}",
                    ha="center", va="bottom", fontsize=7)
    ax.grid(axis="y", alpha=0.3, which="both")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(FIG / "fig2_times.png", dpi=170)
    plt.close(fig)


def map_chart():
    con = duckdb.connect(str(ROOT / "db" / "wh40k_nogeo.duckdb"), read_only=True)
    places = con.execute("SELECT name, lat, lon FROM place").fetchall()
    counts = dict(con.execute("""
        SELECT p.name, count(*) FROM record r JOIN place p ON p.id = r.place_id GROUP BY 1
    """).fetchall())
    pts = con.execute("SELECT lat, lon FROM record USING SAMPLE 8000 ROWS (reservoir, 7)").fetchall()
    muni = con.execute("SELECT lat_min, lat_max, lon_min, lon_max, name FROM municipality").fetchall()
    con.close()

    fig, ax = plt.subplots(figsize=(10.5, 7.5))
    for lat_min, lat_max, lon_min, lon_max, _name in muni:
        ax.add_patch(Rectangle((lon_min, lat_min), lon_max - lon_min, lat_max - lat_min,
                               fill=False, edgecolor="#c9c9c9", linewidth=0.6, alpha=0.55, zorder=1))
    xs = [p[1] for p in pts]; ys = [p[0] for p in pts]
    ax.scatter(xs, ys, s=2, alpha=0.18, color="#3b6fb6", zorder=2, label="записи (выборка 8 000 из 50 000)")
    px = [p[2] for p in places]; py = [p[1] for p in places]
    ax.scatter(px, py, s=70, marker="*", color="#c0392b", zorder=4, label=f"населённые пункты ({len(places)})")
    offsets = [(5, 5), (6, -12), (-10, 8), (8, 10), (-6, -16), (4, -14)]
    for i, (name, lat, lon) in enumerate(places):
        dx, dy = offsets[i % len(offsets)]
        ax.annotate(f"{name}\n({counts.get(name, 0)})", (lon, lat), fontsize=5.6,
                    xytext=(dx, dy), textcoords="offset points", zorder=5,
                    arrowprops=dict(arrowstyle="-", linewidth=0.4, color="#999"))
    ax.text(0.01, 0.01, "серые прямоугольники — bbox муниципалитетов (аппроксимация в nogeo-варианте)",
            transform=ax.transAxes, fontsize=7.5, color="#666")
    ax.set_xlabel("долгота, °E"); ax.set_ylabel("широта, °N")
    stats = json.loads((ROOT / "data" / "generation_stats.json").read_text(encoding="utf-8"))
    b = stats["bounds"]
    ax.set_title(f"50 000 записей по {stats['places_total']} НП Коми (bounds {b['minlat']:.2f}–{b['maxlat']:.2f}°N, {b['minlon']:.2f}–{b['maxlon']:.2f}°E)")
    ax.grid(alpha=0.25)
    ax.legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "fig3_map.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    er_diagram()
    times_chart()
    map_chart()
    print("figures:", sorted(p.name for p in FIG.iterdir()))
