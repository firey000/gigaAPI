#!/usr/bin/env python3
"""Загрузка данных в DuckDB: создание двух БД (geo / nogeo), наполнение, индексы, ANALYZE.

CSV загружаются оператором DuckDB COPY FROM во временные staging-таблицы
(для таблиц без преобразований — непосредственно в целевые). Затем выполняются
необходимые INSERT ... SELECT преобразования: GEOMETRY point, WKT полигонов,
NULL/DATE casts и двухпроходная загрузка self-FK faction.

Использование:
    python generator/load_db.py build            # создать обе БД с нуля
    python generator/load_db.py build --variant geo
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
TABLES = DATA / "tables"
DDL = ROOT / "ddl"
DB_DIR = ROOT / "db"

# порядок загрузки важен для FK
LOAD_ORDER = ["record_type", "place", "faction", "race", "rank", "equipment", "image", "record",
              "record_faction", "record_equipment", "municipality"]


def sql_path(path: Path) -> str:
    """SQL-литерал абсолютного пути с корректным экранированием апострофа."""
    return str(path.resolve()).replace("'", "''")


def copy_csv(con: duckdb.DuckDBPyConnection, table: str, path: Path) -> None:
    """Загрузить CSV оператором DuckDB COPY, с заголовком и пустыми полями как NULL."""
    if not path.is_file():
        raise FileNotFoundError(f"CSV not found: {path}")
    con.execute(
        f"COPY {table} FROM '{sql_path(path)}' "
        "(HEADER, DELIMITER ',', QUOTE '\"', ESCAPE '\"', NULLSTR '')"
    )


def run_script(con: duckdb.DuckDBPyConnection, path: Path):
    sql = path.read_text(encoding="utf-8")
    for stmt in split_sql(sql):
        con.execute(stmt)


def split_sql(sql: str) -> list[str]:
    """Разбиение SQL на операторы (учитываем строки и комментарии)."""
    stmts, cur, in_str, in_comment = [], [], False, False
    i = 0
    while i < len(sql):
        ch = sql[i]
        if in_comment:
            if ch == "\n":
                in_comment = False
                cur.append(ch)
        elif in_str:
            cur.append(ch)
            if ch == "'":
                in_str = False
        else:
            if ch == "'":
                in_str = True
                cur.append(ch)
            elif ch == "-" and i + 1 < len(sql) and sql[i + 1] == "-":
                in_comment = True
                i += 1
            elif ch == ";":
                s = "".join(cur).strip()
                if s:
                    stmts.append(s)
                cur = []
            else:
                cur.append(ch)
        i += 1
    s = "".join(cur).strip()
    if s:
        stmts.append(s)
    return stmts


def stage_table(con: duckdb.DuckDBPyConnection, name: str, columns: str, csv_path: Path) -> None:
    con.execute(f"CREATE TEMP TABLE {name} ({columns})")
    copy_csv(con, name, csv_path)


def build_variant(variant: str) -> dict:  # noqa: C901
    DB_DIR.mkdir(parents=True, exist_ok=True)
    db_path = DB_DIR / f"wh40k_{variant}.duckdb"
    for suffix in ("", ".wal"):
        p = Path(str(db_path) + suffix)
        if p.exists():
            p.unlink()
    con = duckdb.connect(str(db_path))
    t0 = time.perf_counter()
    if variant == "geo":
        con.execute("INSTALL spatial")
        con.execute("LOAD spatial")
        con.execute("SET geometry_always_xy = true")

    run_script(con, DDL / f"{variant}_schema.sql")

    # CSV import uses DuckDB COPY FROM. Temp staging tables permit the geo-only
    # geometry conversion and preserve CSV nulls without pre-processing files.
    load_times = {}
    for t in LOAD_ORDER:
        csv_name = "records.csv" if t == "record" else f"{t}.csv"
        f = TABLES / csv_name
        ts = time.perf_counter()

        if t == "record_type":
            copy_csv(con, "record_type", f)

        elif t == "place":
            stage_table(con, "_stg_place", "id INTEGER, name VARCHAR, lat DOUBLE, lon DOUBLE", f)
            if variant == "geo":
                con.execute("""
                    INSERT INTO place (id, name, lat, lon, geom)
                    SELECT id, name, lat, lon, ST_Point(lon, lat) FROM _stg_place
                """)
            else:
                con.execute("INSERT INTO place (id, name, lat, lon) SELECT id, name, lat, lon FROM _stg_place")
            con.execute("DROP TABLE _stg_place")

        elif t == "faction":
            stage_table(con, "_stg_faction",
                        "id INTEGER, name VARCHAR, full_name VARCHAR, parent_id VARCHAR", f)
            # DuckDB checks self-FKs while inserting; load roots before children.
            con.execute("""
                INSERT INTO faction (id, name, full_name, parent_id)
                SELECT id, name, full_name, NULLIF(parent_id, '')::INTEGER
                FROM _stg_faction WHERE NULLIF(parent_id, '') IS NULL
            """)
            con.execute("""
                INSERT INTO faction (id, name, full_name, parent_id)
                SELECT id, name, full_name, NULLIF(parent_id, '')::INTEGER
                FROM _stg_faction WHERE NULLIF(parent_id, '') IS NOT NULL
            """)
            con.execute("DROP TABLE _stg_faction")

        elif t in ("race", "rank", "equipment", "image"):
            copy_csv(con, t, f)

        elif t == "record":
            stage_table(con, "_stg_record", """
                id VARCHAR, source_id VARCHAR, id_num INTEGER, is_source INTEGER,
                type_id INTEGER, place_id INTEGER, faction_id INTEGER,
                race_id VARCHAR, rank_id VARCHAR, image_id INTEGER,
                name VARCHAR, name_ru VARCHAR, description VARCHAR, danger VARCHAR,
                first_appearance VARCHAR, lat DOUBLE, lon DOUBLE
            """, f)
            common_select = """
                SELECT id, source_id, type_id, place_id, faction_id,
                       NULLIF(race_id, '')::INTEGER, NULLIF(rank_id, '')::INTEGER,
                       image_id, name, name_ru, description, NULLIF(danger, ''),
                       NULLIF(first_appearance, '')::DATE, lat, lon
                FROM _stg_record
            """
            if variant == "geo":
                con.execute("""
                    INSERT INTO record (id, source_id, type_id, place_id, faction_id, race_id, rank_id,
                                        image_id, name, name_ru, description, danger, first_appearance,
                                        lat, lon, geom)
                    SELECT id, source_id, type_id, place_id, faction_id,
                           NULLIF(race_id, '')::INTEGER, NULLIF(rank_id, '')::INTEGER,
                           image_id, name, name_ru, description, NULLIF(danger, ''),
                           NULLIF(first_appearance, '')::DATE, lat, lon, ST_Point(lon, lat)
                    FROM _stg_record
                """)
            else:
                con.execute(f"INSERT INTO record (id, source_id, type_id, place_id, faction_id, race_id, rank_id, image_id, name, name_ru, description, danger, first_appearance, lat, lon) {common_select}")
            con.execute("DROP TABLE _stg_record")

        elif t == "record_faction":
            copy_csv(con, "record_faction", f)

        elif t == "record_equipment":
            copy_csv(con, "record_equipment", f)

        elif t == "municipality":
            stage_table(con, "_stg_municipality", """
                id INTEGER, name VARCHAR, lat_min DOUBLE, lat_max DOUBLE,
                lon_min DOUBLE, lon_max DOUBLE, wkt VARCHAR
            """, f)
            if variant == "geo":
                con.execute("""
                    INSERT INTO municipality (id, name, lat_min, lat_max, lon_min, lon_max, geom)
                    SELECT id, name, lat_min, lat_max, lon_min, lon_max, ST_GeomFromText(wkt)
                    FROM _stg_municipality
                """)
            else:
                con.execute("""
                    INSERT INTO municipality (id, name, lat_min, lat_max, lon_min, lon_max)
                    SELECT id, name, lat_min, lat_max, lon_min, lon_max FROM _stg_municipality
                """)
            con.execute("DROP TABLE _stg_municipality")

        load_times[t] = round((time.perf_counter() - ts) * 1000, 1)

    load_total = time.perf_counter() - t0

    # ---- контрольная проверка ссылочной целостности (FK)
    fk_errors = {}
    checks = {
        "record.type_id": "SELECT count(*) FROM record r LEFT JOIN record_type t ON t.id = r.type_id WHERE r.type_id IS NOT NULL AND t.id IS NULL",
        "record.place_id": "SELECT count(*) FROM record r LEFT JOIN place p ON p.id = r.place_id WHERE p.id IS NULL",
        "record.faction_id": "SELECT count(*) FROM record r LEFT JOIN faction f ON f.id = r.faction_id WHERE r.faction_id IS NOT NULL AND f.id IS NULL",
        "record.race_id": "SELECT count(*) FROM record r LEFT JOIN race x ON x.id = r.race_id WHERE r.race_id IS NOT NULL AND x.id IS NULL",
        "record.rank_id": "SELECT count(*) FROM record r LEFT JOIN rank x ON x.id = r.rank_id WHERE r.rank_id IS NOT NULL AND x.id IS NULL",
        "record.image_id": "SELECT count(*) FROM record r LEFT JOIN image x ON x.id = r.image_id WHERE r.image_id IS NOT NULL AND x.id IS NULL",
        "record_faction.record_id": "SELECT count(*) FROM record_faction rf LEFT JOIN record r ON r.id = rf.record_id WHERE r.id IS NULL",
        "record_faction.faction_id": "SELECT count(*) FROM record_faction rf LEFT JOIN faction f ON f.id = rf.faction_id WHERE f.id IS NULL",
        "record_equipment.record_id": "SELECT count(*) FROM record_equipment re LEFT JOIN record r ON r.id = re.record_id WHERE r.id IS NULL",
        "record_equipment.equipment_id": "SELECT count(*) FROM record_equipment re LEFT JOIN equipment e ON e.id = re.equipment_id WHERE e.id IS NULL",
        "faction.parent_id": "SELECT count(*) FROM faction c LEFT JOIN faction p ON p.id = c.parent_id WHERE c.parent_id IS NOT NULL AND p.id IS NULL",
        "coords_outside_bounds": "SELECT count(*) FROM record WHERE lat NOT BETWEEN 59.5835 AND 67.5222 OR lon NOT BETWEEN 47.94 AND 64.0477",
    }
    for name, sql in checks.items():
        fk_errors[name] = con.execute(sql).fetchone()[0]
    if any(fk_errors.values()):
        raise RuntimeError(f"FK/CHECK validation failed: {fk_errors}")

    # ---- индексы
    ts = time.perf_counter()
    run_script(con, DDL / f"{variant}_indexes.sql")
    index_time = time.perf_counter() - ts

    # ---- статистика
    ts = time.perf_counter()
    con.execute("ANALYZE")
    analyze_time = time.perf_counter() - ts
    con.execute("CHECKPOINT")
    con.close()

    size_bytes = db_path.stat().st_size
    counts = {}
    con = duckdb.connect(str(db_path), read_only=True)
    for t in LOAD_ORDER:
        counts[t] = con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
    con.close()
    meta = {
        "variant": variant,
        "db_file": str(db_path.relative_to(ROOT)),
        "load_time_s": round(load_total, 2),
        "load_time_per_table_ms": load_times,
        "index_build_time_s": round(index_time, 2),
        "analyze_time_s": round(analyze_time, 2),
        "size_bytes": size_bytes,
        "size_mb": round(size_bytes / 1024 / 1024, 2),
        "row_counts": counts,
        "fk_validation_errors": fk_errors,
    }
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build"])
    ap.add_argument("--variant", choices=["geo", "nogeo"], default=None)
    args = ap.parse_args()
    variants = [args.variant] if args.variant else ["geo", "nogeo"]
    results = {}
    for v in variants:
        results[v] = build_variant(v)
    meta_path = DB_DIR / "load_meta.json"
    existing = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    existing.update(results)
    meta_path.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
