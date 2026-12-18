#!/usr/bin/env python3
"""Сборка report.pdf (отчёт по практическому заданию) из данных проекта.

Данные берутся из results/summary.json, results/parity.json, db/load_meta.json,
data/generation_stats.json, results/plans/*, results/figures/*.
"""
from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, Preformatted,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
FIG = RES / "figures"
OUT = ROOT / "report.pdf"

FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
pdfmetrics.registerFont(TTFont("DejaVu", str(FONT_DIR / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DejaVuMono", str(FONT_DIR / "DejaVuSansMono.ttf")))
# курсив в системе отсутствует — используем обычное начертание для italic-стилей
pdfmetrics.registerFontFamily("DejaVu", normal="DejaVu", bold="DejaVu-Bold",
                              italic="DejaVu", boldItalic="DejaVu-Bold")

ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Heading1"], fontName="DejaVu-Bold", fontSize=15,
                    leading=19, spaceBefore=14, spaceAfter=8, textColor=colors.HexColor("#1f3864"))
H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontName="DejaVu-Bold", fontSize=12,
                    leading=15, spaceBefore=10, spaceAfter=5, textColor=colors.HexColor("#2e5597"))
BODY = ParagraphStyle("Body", parent=ss["BodyText"], fontName="DejaVu", fontSize=9.2,
                      leading=13.2, alignment=TA_JUSTIFY, spaceAfter=4)
SMALL = ParagraphStyle("Small", parent=BODY, fontSize=7.8, leading=10.5)
CAPTION = ParagraphStyle("Caption", parent=BODY, fontName="DejaVu", fontSize=8.2,
                         leading=11, alignment=TA_CENTER, spaceBefore=3, spaceAfter=8,
                         textColor=colors.HexColor("#444"))
MONO = ParagraphStyle("Mono", parent=BODY, fontName="DejaVuMono", fontSize=6.6, leading=8.1,
                      alignment=0, backColor=colors.HexColor("#f5f6f8"), borderPadding=4,
                      spaceBefore=2, spaceAfter=8, leftIndent=2, rightIndent=2)
TITLE = ParagraphStyle("Title", parent=ss["Title"], fontName="DejaVu-Bold", fontSize=17,
                       leading=22, alignment=TA_CENTER, textColor=colors.HexColor("#1f3864"))


def P(t, st=BODY):
    return Paragraph(t, st)


def table(rows, widths, header=True, font_size=7.6, align="LEFT", zebra=True):
    data = [[Paragraph(str(c), ParagraphStyle("c", parent=SMALL, fontSize=font_size, leading=font_size + 2.4,
                                               alignment=(1 if align == "CENTER" else 0))) for c in r]
            for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0, hAlign="LEFT")
    style = [
        ("FONTNAME", (0, 0), (-1, -1), "DejaVu"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#b9c2d0")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.5), ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
        ("TOPPADDING", (0, 0), (-1, -1), 2.6), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.6),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbe5f1")),
                  ("FONTNAME", (0, 0), (-1, 0), "DejaVu-Bold")]
    if zebra:
        for i in range(1 if header else 0, len(data)):
            if i % 2 == 0:
                style.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#f6f8fb")))
    t.setStyle(TableStyle(style))
    return t


def clean_box(text: str, width: int = 116) -> str:
    """Убирает рамки юникод-таблиц DuckDB и обрезает слишком длинные строки."""
    tr = str.maketrans({
        "╭": " ", "╮": " ", "╰": " ", "╯": " ", "├": " ", "┤": " ", "┬": " ", "┴": " ",
        "┼": " ", "─": " ", "│": " ", "┃": " ", "┒": " ", "┖": " ", "┚": " ", "┎": " ",
    })
    out = []
    for line in text.translate(tr).splitlines():
        line = " ".join(line.split())
        if not line or set(line) <= set(" -+|"):
            continue
        if len(line) > width:
            line = line[:width - 1] + "…"
        out.append("  " + line)
    return "\n".join(out)


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("DejaVu", 7.5)
    canvas.setFillColor(colors.HexColor("#666"))
    canvas.drawString(18 * mm, 10 * mm, "Практическое задание: Warhammer 40,000 / Республика Коми — DuckDB + spatial")
    canvas.drawRightString(210 * mm - 18 * mm, 10 * mm, f"стр. {doc.page}")
    canvas.restoreState()


def main():
    s = json.loads((RES / "summary.json").read_text(encoding="utf-8"))
    parity = json.loads((RES / "parity.json").read_text(encoding="utf-8"))
    meta = json.loads((ROOT / "db" / "load_meta.json").read_text(encoding="utf-8"))
    gen = json.loads((ROOT / "data" / "generation_stats.json").read_text(encoding="utf-8"))
    b = gen["bounds"]
    rpp = gen["records_per_place"]
    _place_hi = max(rpp.items(), key=lambda x: x[1])
    _place_lo = min(rpp.items(), key=lambda x: x[1])

    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=17 * mm, rightMargin=17 * mm,
                            topMargin=16 * mm, bottomMargin=17 * mm,
                            title="Отчёт: догенерация датасета и сравнение геопространственных запросов",
                            author="Михайлов Данил")
    story = []

    # ------------------------------------------------------------- титул
    story.append(Spacer(1, 22 * mm))
    story.append(P("Отчёт по практическому заданию", TITLE))
    story.append(Spacer(1, 3 * mm))
    story.append(P("«Расширение (догенерация) датасета до 50 000 записей, приведение к 3НФ и "
                   "сравнительный анализ геопространственных и обычных запросов»",
                   ParagraphStyle("sub", parent=TITLE, fontSize=12, leading=16,
                                  textColor=colors.HexColor("#333"))))
    story.append(Spacer(1, 12 * mm))
    story.append(table([
        ["Студент", "Михайлов Данил"],
        ["Датасет", "Warhammer 40,000 (XML), Республика Коми"],
        ["СУБД", "DuckDB 2.0.1 + расширение spatial (ревизия 37bff11aea)"],
        ["Seed генерации", str(gen["seed"])],
        ["Объём данных", f"50 000 записей ({gen['source_records']} исходных + {gen['generated_records']} сгенерированных)"],
        ["Варианты БД", "dataset_geo (GEOMETRY + R-tree) и dataset_nogeo (DOUBLE lat/lon + B-tree)"],
        ["Замеры", "13 запросов × 2 варианта: «холодный» прогон + 2 прогрева + 5 замеров"],
    ], widths=[38 * mm, 138 * mm], header=False, font_size=8.6))
    story.append(Spacer(1, 8 * mm))
    story.append(P("Репозиторий проекта: <link href='https://github.com/firey000/gigaAPI'>github.com/firey000/gigaAPI</link>. "
                   "Структура и инструкция запуска приведены в README.md. Все числа в отчёте получены "
                   "скриптами проекта на одной машине (Intel Xeon @ 2.60 GHz, 2 потока, 1,4 GiB RAM) "
                   "и сохранены в results/ и db/load_meta.json."))
    story.append(PageBreak())

    # ------------------------------------------------------------- 1
    story.append(P("1. Исходный датасет и выданная СУБД", H1))
    story.append(P(f"Датасет: <b>Warhammer 40,000</b>, XML (<font face='DejaVuMono'>data/source_dataset.xml</font>; "
                   f"metadata XML указывает лицензию CC BY-NC-SA 4.0), "
                   f"260 записей в 4 разделах, 6 исходных типов; в records встречается {gen['source_place_labels']} разных НП. "
                   f"Метаданные заявляют bounds lat {gen['declared_bounds']['minlat']}–{gen['declared_bounds']['maxlat']}, "
                   f"lon {gen['declared_bounds']['minlon']}–{gen['declared_bounds']['maxlon']}, но "
                   f"{gen['source_coord_outside_declared_bounds']} исходных точек выходят за заявленные границы. "
                   f"Чтобы сохранить исходные координаты, effective bounds расширены до lat {b['minlat']}–{b['maxlat']}, "
                   f"lon {b['minlon']}–{b['maxlon']}. Исходный XML также содержит 2 повторяющихся ID "
                   f"(WH-VH-002 и WH-VH-003); точный ID сохраняется в source_id, а внутренний PK дезамбигуируется. "
                   f"В XML нет danger/first_appearance; для исходных строк эти дополнительные поля оставлены NULL. "
                   f"В каталоге 26 НП: 21 наблюдаемый в XML и 5 дополнительных для покрытия задания."))
    story.append(P("Выданная СУБД — <b>DuckDB 2.0.1 с расширением spatial</b> (векторно-колоночная "
                   "аналитическая СУБД, расширение подключается командами <font face='DejaVuMono'>INSTALL spatial; "
                   "LOAD spatial;</font>). Пространственные возможности: тип GEOMETRY, GEOS-совместимые функции "
                   "ST_*, R-tree индексы (CREATE INDEX … USING RTREE), ST_Distance_Sphere / ST_Distance_Spheroid, "
                   "ST_MakeEnvelope, ST_Intersects, ST_Contains, spatial join. Ограничения: KNN-оператора "
                   "&lt;-&gt; для GEOMETRY нет; ST_DWithin считает евклидово расстояние в единицах координат; "
                   "GEOMETRY не хранит SRID, axis order по умолчанию [LAT, LON] — поэтому в geo-соединениях "
                   "выставляется <font face='DejaVuMono'>SET geometry_always_xy = true</font>."))
    story.append(P("Генератор сохраняет исходные атрибуты, координаты и тексты; 5 вспомогательных НП добавлены "
                   "из каталога населённых пунктов Коми, чтобы довести покрытие до 26. Доля типов и распределение "
                   "по НП после догенерации показаны на рис. 2 и в таблицах 1–2.", BODY))

    # ------------------------------------------------------------- 2
    story.append(P("2. Схема БД (3НФ)", H1))
    story.append(P("Схема приведена к третьей нормальной форме; DDL — в ddl/geo_schema.sql и ddl/nogeo_schema.sql "
                   "(различаются только наличием GEOMETRY и типом municipality). Справочники: record_type, place, "
                   "faction (иерархия через parent_id), race, rank, equipment, image. Основная таблица record "
                   "ссылается на справочники внешними ключами; списки «фракция / фракция» и «снаряжение, "
                   "снаряжение» вынесены в ассоциативные таблицы record_faction и record_equipment (m:n). "
                   "Повторяющихся групп и списков в одном поле нет; название фракции не зависит от записи — "
                   "транзитивных зависимостей нет. Таблица municipality (полигоны Вороного по 26 НП) добавлена "
                   "для запроса №9; в nogeo-варианте от неё остаются только bbox-границы."))
    story.append(Image(str(FIG / "fig1_er.png"), width=172 * mm, height=108 * mm))
    story.append(P("Рис. 1. ER-диаграмма (3НФ) и связи таблиц. Стрелки — от дочерней таблицы к родительской.", CAPTION))
    story.append(P(f"Ограничения: PRIMARY KEY (record.id), исходный идентификатор отдельно в source_id; FOREIGN KEY на все "
                   f"справочники и ассоциативные таблицы, NOT NULL для обязательных полей, CHECK на координаты "
                   f"(lat {b['minlat']}–{b['maxlat']}; lon {b['minlon']}–{b['maxlon']}; для geom — ST_X/ST_Y), "
                   f"CHECK на danger (для источника NULL). После загрузки "
                   "выполнена контрольная проверка ссылочной целостности: все 12 проверок дали 0 нарушений "
                   "(db/load_meta.json → fk_validation_errors). Особенность DuckDB: FK проверяются при вставке, "
                   "поэтому самоссылающийся faction.parent_id загружается в два прохода (корневые фракции, "
                   "затем подфракции)."))

    # ------------------------------------------------------------- 3
    story.append(P("3. Генерация датасета", H1))
    story.append(P(f"Генерация выполняется скриптом generator/generate.py (Python; seed <b>{gen['seed']}</b>). "
                   f"Скрипт читает исходный XML, сохраняет все {gen['source_records']} строки и добавляет "
                   f"{gen['generated_records']} новых с ID WH-GEN-00261–WH-GEN-50000. Исходные ID записываются "
                   f"в source_id; внутренний PK для двух повторов получает суффикс #1/#2. "
                   "Текстовые поля (имена, описания, названия снаряжения и фракций) при наличии ключа "
                   "запрашиваются через API GigaChat (generator/gigaChat_client.py; ключ берётся только из "
                   "переменной окружения GIGACHAT_AUTH_KEY и в репозиторий не попадает, ответы кэшируются в "
                   "data/gigachat_cache.json). В данной сборке ключ не задавался, поэтому использованы "
                   "локальные детерминированные шаблоны (generation_stats.json → text_source = "
                   "\"offline-templates\"); структура ID, координат и связей от источника текстов не зависит."))
    story.append(P(f"Координаты не генерируются GigaChat: каждая новая запись привязывается к случайному НП "
                   f"(не менее 100 на каждый) и получает нормальное смещение σ_lat = 0,05°, σ_lon = 0,075° "
                   f"с отсечением по effective bounds. Проверка всех 50 000 точек прошла; фактический диапазон "
                   f"lat {gen['lat_min']:.3f}–{gen['lat_max']:.3f}, lon {gen['lon_min']:.3f}–{gen['lon_max']:.3f}. "
                   f"Максимум/минимум по НП: {_place_hi[0]} ({_place_hi[1]}) / {_place_lo[0]} ({_place_lo[1]})."))
    story.append(P(f"Нормализация: списки equipment/faction разложены в справочники и связи m:n; для генерации "
                   f"расширены словари текстовых шаблонов. Итоговые справочники: {gen['reference_counts']['record_type']} типов, "
                   f"{gen['reference_counts']['place']} НП, {gen['reference_counts']['faction']} фракций, "
                   f"{gen['reference_counts']['race']} рас, {gen['reference_counts']['rank']} званий, "
                   f"{gen['reference_counts']['equipment']} единиц снаряжения, {gen['reference_counts']['image']} изображений; "
                   f"связи: {gen['record_equipment_pairs']:,} record–equipment и {gen['record_faction_pairs']:,} record–faction."))
    story.append(Image(str(FIG / "fig3_map.png"), width=150 * mm, height=107 * mm))
    story.append(P("Рис. 2. Распределение записей по 26 НП (выборка 8 000 из 50 000). Серые прямоугольники — "
                   "bbox муниципалитетов, используемые в nogeo-аппроксимации запроса №9.", CAPTION))
    story.append(P(f"Таблица 1. Распределение по {gen['places_total']} НП; минимум на НП — "
                   f"{_place_lo[1]}, максимум — {_place_hi[1]} (требование ≥ 100 выполнено).", CAPTION))
    items = sorted(rpp.items(), key=lambda x: -x[1])
    rows = [["НП", "Записей", "НП", "Записей", "НП", "Записей"]]
    third = (len(items) + 2) // 3
    for i in range(third):
        r = []
        for c in range(3):
            j = i + c * third
            if j < len(items):
                r += [items[j][0], items[j][1]]
            else:
                r += ["", ""]
        rows.append(r)
    story.append(table(rows, widths=[36 * mm, 18 * mm] * 3, font_size=7.0))
    story.append(Spacer(1, 3 * mm))
    story.append(P("Таблица 2. Распределение по типам сущностей.", CAPTION))
    trows = [["Тип", "Записей", "Доля"]]
    for k, v in sorted(gen["records_per_type"].items(), key=lambda x: -x[1]):
        trows.append([k, v, f"{v / gen['total_records'] * 100:.1f} %"])
    story.append(table(trows, widths=[45 * mm, 30 * mm, 30 * mm], font_size=8.0))

    # ------------------------------------------------------------- 4
    story.append(P("4. DDL и индексы", H1))
    story.append(P("Схема geo-варианта (фрагмент; полный текст — ddl/geo_schema.sql):", BODY))
    story.append(Preformatted(f"""LOAD spatial; SET geometry_always_xy = true;
CREATE TABLE place (id INTEGER PRIMARY KEY, name VARCHAR NOT NULL UNIQUE,
  lat DOUBLE NOT NULL, lon DOUBLE NOT NULL, geom GEOMETRY NOT NULL,
  CHECK (lat BETWEEN {b['minlat']} AND {b['maxlat']}), CHECK (lon BETWEEN {b['minlon']} AND {b['maxlon']}),
  CHECK (ST_X(geom) BETWEEN {b['minlon']} AND {b['maxlon']} AND ST_Y(geom) BETWEEN {b['minlat']} AND {b['maxlat']}));
CREATE TABLE record (id VARCHAR PRIMARY KEY, source_id VARCHAR,
  type_id INTEGER NOT NULL, place_id INTEGER NOT NULL, faction_id INTEGER,
  race_id INTEGER, rank_id INTEGER, image_id INTEGER, name VARCHAR NOT NULL,
  name_ru VARCHAR NOT NULL, description VARCHAR NOT NULL, danger VARCHAR,
  first_appearance DATE, lat DOUBLE NOT NULL, lon DOUBLE NOT NULL, geom GEOMETRY NOT NULL,
  FOREIGN KEY (type_id) REFERENCES record_type(id), ...,
  CHECK (ST_X(geom) BETWEEN {b['minlon']} AND {b['maxlon']} AND ST_Y(geom) BETWEEN {b['minlat']} AND {b['maxlat']}));
CREATE INDEX idx_record_geom ON record USING RTREE (geom);
CREATE INDEX idx_record_latlon ON record (lat, lon);""", MONO))
    story.append(P("В nogeo-варианте те же таблицы без GEOMETRY; municipality хранит только bbox; индексы — "
                   "B-tree (ART) по lat, lon, (lat, lon), place(lat, lon), а также по внешним ключам и полям "
                   "фильтрации (type_id, faction_id, race_id, rank_id, danger)."))
    story.append(P("Отличия синтаксиса DuckDB Spatial от PostGIS, учтённые в запросах: точки создаются "
                   "ST_Point(lon, lat), bbox — ST_MakeEnvelope(xmin, ymin, xmax, ymax); ST_DWithin(geom, geom, d) "
                   "работает в градусах (используется как индексный префильтр), точная метрика — "
                   "ST_Distance_Sphere (метры, R = 6 371 000 м); аналога ST_SnapToGrid/ST_HexagonGrid нет — "
                   "сетка считается через floor(ST_X(geom)/step), floor(ST_Y(geom)/step); оператора &lt;-&gt; "
                   "для GEOMETRY нет, KNN выполняется сортировкой по ST_Distance_Sphere."))

    # ------------------------------------------------------------- 5
    story.append(P("5. Время загрузки и размер БД", H1))
    rows = [["Вариант", "Таблиц", "Строк record", "Загрузка, с", "Индексы, с", "ANALYZE, с", "Размер БД, МБ"]]
    for v in ("geo", "nogeo"):
        m = meta[v]
        rows.append([v, len(m["row_counts"]), f"{m['row_counts']['record']:,}".replace(",", " "),
                     f"{m['load_time_s']:.2f}", f"{m['index_build_time_s']:.2f}",
                     f"{m['analyze_time_s']:.2f}", f"{m['size_mb']:.2f}"])
    story.append(table(rows, widths=[22 * mm, 18 * mm, 26 * mm, 26 * mm, 24 * mm, 24 * mm, 28 * mm], font_size=7.8))
    _m_geo, _m_nogeo = meta["geo"], meta["nogeo"]
    story.append(P("Таблица 3. Время загрузки (COPY FROM CSV во временные staging-таблицы + INSERT … SELECT для преобразований, включая создание DDL), построение "
                   "индексов, ANALYZE и CHECKPOINT; размер файла БД. Обе БД загружены на одной машине с "
                   "одинаковыми настройками. geo-БД немного меньше: R-tree компактнее пяти ART-индексов по "
                   "координатам nogeo, а lat/lon в geo хорошо сжимаются как обычные DOUBLE.", CAPTION))

    # ------------------------------------------------------------- 6
    story.append(P("6. Результаты измерений", H1))
    story.append(P("Методика: 13 запросов (10 обязательных; Q01 — с подвариантами 10/50/100 км, Q02 — k = 10 и 100) "
                   "в двух вариантах. Для каждой пары (запрос, вариант) — отдельное соединение: «холодный» прогон "
                   "(первый запрос на новом соединении, строка run = cold в measurements.csv), 2 прогревочных "
                   "прогона и 5 замеров. Время — обёртка execute()+fetchall() (Python, мс), включает передачу "
                   "результата. Кэш ОС не сбрасывался; настройки СУБД одинаковы (threads = 2, memory_limit "
                   "авто ≈ 1,4 GiB, index_scan_max_count = 2048, index_scan_percentage = 0,001, "
                   "geometry_always_xy = true для geo). Параметры запросов одинаковы в geo и nogeo "
                   "(queries/params.json): точка — Сыктывкар (50,8364° в. д., 61,6688° с. ш.), bbox "
                   "50,5–51,0 / 61,4–61,9, фракция «Империум» (id 1), тип «персонаж» (id 4)."))
    names = {
        "Q01": "Q01. Радиус 50 км", "Q01_10km": "Q01. Радиус 10 км", "Q01_100km": "Q01. Радиус 100 км",
        "Q02": "Q02. KNN, k = 10", "Q02_100": "Q02. KNN, k = 100", "Q03": "Q03. Bounding box",
        "Q04": "Q04. KNN + фильтр", "Q05": "Q05. Агрегация в радиусе", "Q06": "Q06. Ближайший НП",
        "Q07": "Q07. Плотность по сетке", "Q08": "Q08. Top-10 НП", "Q09": "Q09. Муниципалитеты",
        "Q10": "Q10. Комбинированный",
    }
    order = ["Q01", "Q01_10km", "Q01_100km", "Q02", "Q02_100", "Q03", "Q04", "Q05", "Q06", "Q07",
             "Q08", "Q09", "Q10"]
    rows = [["Запрос", "Строк", "geo: min / мед. / max, мс", "nogeo: min / мед. / max, мс",
             "nogeo/geo (мед.)", "Индекс в плане geo"]]
    for q in order:
        g, n = s[f"{q}|geo"], s[f"{q}|nogeo"]
        def fmt(x):
            return f"{x:.1f}" if x >= 10 else f"{x:.2f}"
        rows.append([names[q], f"{g['rows']:,}".replace(",", " "),
                     f"{fmt(g['min_ms'])} / {fmt(g['median_ms'])} / {fmt(g['max_ms'])}",
                     f"{fmt(n['min_ms'])} / {fmt(n['median_ms'])} / {fmt(n['max_ms'])}",
                     f"×{n['median_ms'] / g['median_ms']:.2f}",
                     g["indexes_used"] or "—"])
    story.append(table(rows, widths=[38 * mm, 15 * mm, 34 * mm, 34 * mm, 19 * mm, 27 * mm], font_size=6.9,
                       align="CENTER"))
    story.append(P("Таблица 4. Измерения geo vs nogeo: min / медиана / max по 5 замерам. Столбец «nogeo/geo» > 1 "
                   "означает, что nogeo быстрее. Индекс в плане geo — имена индексов, реально встречающиеся в "
                   "EXPLAIN/EXPLAIN ANALYZE (results/plans/geo/*).", CAPTION))
    story.append(Image(str(FIG / "fig2_times.png"), width=172 * mm, height=72 * mm))
    story.append(P("Рис. 3. Медианное время выполнения запросов (логарифмическая шкала).", CAPTION))
    match = [q for q in order if parity[q]["match"]]
    story.append(P(f"Эквивалентность: число строк geo/nogeo совпало во всех {len(match)} запросах. В Q09 "
                   f"geo-полигоны распределяют 50 000 точек, а bbox-аппроксимация nogeo переучитывает точки "
                   f"из-за перекрывающихся прямоугольников (сумма 75 825); лидеры bbox — Айкино (5 667), "
                   f"Кослан (4 219), Ветью (4 016); лидер geo — Корткерос (2 259). "
                   f"Это известное ограничение прямоугольной аппроксимации."))
    # cold runs
    rows = [["Запрос", "geo cold, мс", "geo med, мс", "nogeo cold, мс", "nogeo med, мс"]]
    for q in order:
        g, n = s[f"{q}|geo"], s[f"{q}|nogeo"]
        rows.append([q, f"{g['cold_ms']:.1f}", f"{g['median_ms']:.1f}", f"{n['cold_ms']:.1f}", f"{n['median_ms']:.1f}"])
    story.append(Spacer(1, 2 * mm))
    story.append(table(rows, widths=[24 * mm, 28 * mm, 28 * mm, 28 * mm, 28 * mm], font_size=7.6, align="CENTER"))
    story.append(P("Таблица 5. «Холодный» запуск (первый запрос на новом соединении) против медианы прогретых "
                   "прогонов. Разница мала — данные полностью помещаются в кэш; кэш ОС не сбрасывался.", CAPTION))

    # ------------------------------------------------------------- 7
    story.append(P("7. Примеры планов выполнения", H1))
    story.append(P("<b>Q03 (bbox), geo.</b> Оптимизатор DuckDB выбирает R-tree индекс idx_record_geom — "
                   "«Index Scan» с фильтром ST_Intersects по конверту. Из-за «сборки» остальных колонок по rowid "
                   f"это занимает ~{s['Q03|geo']['median_ms']:.0f} мс, тогда как nogeo-вариант того же запроса "
                   f"(Seq Scan с фильтром lat/lon BETWEEN) — ~{s['Q03|nogeo']['median_ms']:.1f} мс:", BODY))
    txt = clean_box((RES / "plans" / "geo" / "Q03_explain.txt").read_text(encoding="utf-8"))
    lines = clean_box(txt).splitlines()
    story.append(Preformatted("\n".join(lines[:14]), MONO))
    story.append(P(f"<b>Q03 (bbox), nogeo.</b> План — Seq Scan с остаточным фильтром по lat и lon; составной "
                   f"B-tree (lat, lon) заведён, результат содержит {s['Q03|nogeo']['rows']:,} строк, но оптимизатор "
                   f"предпочитает колоночное сканирование (порог index_scan_max_count = 2048, "
                   f"index_scan_percentage = 0,001):", BODY))
    txt = clean_box((RES / "plans" / "nogeo" / "Q03_explain.txt").read_text(encoding="utf-8"))
    story.append(Preformatted("\n".join(clean_box(txt).splitlines()[:12]), MONO))
    story.append(P("<b>Q09 (муниципалитеты), geo.</b> Spatial Join ST_Contains с R-tree индексом на record "
                   "(bounds берутся из геометрии муниципалитета):", BODY))
    txt = (RES / "plans" / "geo" / "Q09_explain.txt").read_text(encoding="utf-8")
    ls = [l.rstrip("\n") for l in txt.splitlines()]
    keep = [l for l in ls if any(k in l for k in ("Spatial Join", "Rtree", "Index", "Seq Scan", "Table:", "Conditions", "Groups", "Aggregates", "Bounds"))]
    story.append(Preformatted("\n".join(clean_box("\n".join(keep)).splitlines()[:22]), MONO))
    story.append(P(f"<b>Q01 (радиус 10 км), geo.</b> В плане — R-tree Index Scan с фильтром ST_DWithin; "
                   f"результат содержит {s['Q01_10km|geo']['rows']:,} строк:", BODY))
    txt = clean_box((RES / "plans" / "geo" / "Q01_10km_explain.txt").read_text(encoding="utf-8"))
    ls = [l.rstrip("\n") for l in txt.splitlines()]
    keep = [l for l in ls if any(k in l for k in ("Rtree", "Index", "Table:", "Expression", "ST_", "rows", "Projections"))]
    story.append(Preformatted("\n".join(clean_box("\n".join(keep)).splitlines()[:18]), MONO))
    story.append(P("Полные планы EXPLAIN и EXPLAIN ANALYZE по всем 13 запросам и обоим вариантам — в "
                   "results/plans/geo/ и results/plans/nogeo/; в measurements.csv указан plan_file для каждой "
                   "строки измерения."))

    # ------------------------------------------------------------- 8
    story.append(P("8. Выводы", H1))
    story.append(P("<b>Где пространственные индексы дают выигрыш.</b> Классически — в задачах отбора по "
                   "близости: радиус, bbox/viewport, KNN и пространственный join. В нашем стенде DuckDB 2.0.1 "
                   "R-tree индекс idx_record_geom выбран в планах Q01_10km, Q03 и Q09; для Q01_10km и Q03 "
                   "он <b>медленнее</b> последовательного сканирования. Медианы: "
                   f"Q01_10km — {s['Q01_10km|geo']['median_ms']:.0f} мс против {s['Q01_10km|nogeo']['median_ms']:.1f} мс; "
                   f"Q03 — {s['Q03|geo']['median_ms']:.0f} мс против {s['Q03|nogeo']['median_ms']:.1f} мс. "
                   "Q09 сравнивается также с bbox-аппроксимацией nogeo. Причина архитектурная: R-tree в "
                   "DuckDB Spatial — вспомогательная структура над колоночным row-group-хранилищем; индексный "
                   "скан отдаёт rowid, после чего колонки (id, name, name_ru) «дособираются» из сжатых "
                   "row-group-батчей — на плане это видно как Projection поверх Index Scan. Характерная "
                   "иллюстрация: SELECT count(*) … ST_DWithin только по geom выполняется за ~20 мс, а "
                   f"SELECT id, name … по тому же индексу — за ~{s['Q01_10km|geo']['median_ms']:.0f} мс; вся разница в чтении дополнительных "
                   "колонок через rowid."))
    story.append(P("Дополнительные эксперименты (results/forced_index.csv и index_ablation.csv) показывают "
                   "то же направление: форсированный R-tree Q03 медленнее Seq Scan; удаление R-tree ускоряет "
                   "bbox-запрос на этой выборке, при одинаковом числе строк результата. Таким образом, "
                   "на 50 000 строках колоночное сканирование DuckDB быстрее "
                   "индексного, и удаление R-tree в DuckDB 2.0 часто ускоряет geo-запросы. Это особенность "
                   "реализации DuckDB Spatial, а не пространственных индексов как класса: в PostGIS GiST/KNN "
                   "и MySQL/MariaDB SPATIAL на таких выборках индекс даёт кратный выигрыш."))
    story.append(P("<b>Где разница невелика.</b> KNN без пространственного фильтра (Q02, Q04), сортировки и "
                   "агрегации (Q07, Q08), ближайший НП (Q06) — обе СУБД делают полный проход; разница 0–40 % "
                   "объясняется стоимостью ST_Distance_Sphere против инлайн-гаверсинуса (geo-функция чуть "
                   f"медленнее на 50 000 строк; в Q06 это даже даёт nogeo небольшое преимущество: "
                   f"{s['Q06|nogeo']['median_ms']:.0f} мс против {s['Q06|geo']['median_ms']:.0f} мс). В KNN пространственный индекс не помогает и в классических СУБД без KNN-оператора "
                   "(&lt;-&gt;), поэтому полное сканирование для KNN — ожидаемый результат в обоих вариантах."))
    story.append(P("<b>Ограничения аппроксимации nogeo.</b> (1) bbox-префильтр круга — квадрат, поэтому после него "
                   "обязательна точная проверка гаверсинусом; в Q01/Q05/Q10 она есть, и число строк совпало с "
                   "geo. (2) bbox муниципалитетов перекрываются (полигоны Вороного диагональные), поэтому в Q09 "
                   "одна точка может попасть в несколько bbox: сумма 75 825 ≠ 50 000. Для точности нужны "
                   "полигоны или R-tree/полигональные проверки. (3) Составной B-tree (lat, lon) в DuckDB 2.0 на "
                   "50 000 строк не используется для BETWEEN-диапазонов: оптимизатор выбирает Seq Scan (оценка "
                   "кардинальности выше порога index_scan_max_count = 2048). На других СУБД (PostgreSQL, "
                   "MySQL/MariaDB) аналогичный bbox-запрос шёл бы по B-tree/SPATIAL-индексу."))
    story.append(P("<b>Особенности выбранной СУБД (DuckDB + spatial).</b> Достоинства: простой запуск "
                   "(INSTALL/LOAD spatial), богатый набор ST_*-функций (GEOS), ST_Distance_Sphere/Spheroid, "
                   "spatial join, R-tree индексы, высокая скорость колоночного сканирования и сжатия, "
                   "воспроизводимая сборка БД одной командой. Ограничения: ST_DWithin в градусах (не в метрах), "
                   "нет KNN-оператора &lt;-&gt; для GEOMETRY, нет ST_SnapToGrid/ST_HexagonGrid, GEOMETRY без "
                   "SRID и с axis order [LAT, LON] по умолчанию (нужен geometry_always_xy = true), FOREIGN KEY "
                   "проверяются при вставке (самоссылающийся faction.parent_id — в два прохода), R-tree индекс "
                   "на 50 000 строк проигрывает колоночному Seq Scan при выборке по нескольким колонкам."))
    story.append(P("<b>Итог.</b> Задача выполнена: датасет расширен до 50 000 записей с сохранением исходных "
                   "записей и ID, схема приведена к 3НФ, обе БД (geo и nogeo) собраны с одинаковыми логическими "
                   "данными, 10+ запросов реализованы в двух вариантах с одинаковыми параметрами и проверенной "
                   "эквивалентностью результатов, измерены min/median/max и «холодные» запуски, сохранены планы. "
                   "Geo-вариант семантически удобнее (типы, предикаты, spatial join «из коробки»), но на "
                   "объёме 50 000 записей в DuckDB 2.0 он не быстрее nogeo; на масштабах в миллионы строк и в "
                   "СУБД с развитым пространственным оптимизатором (PostGIS GiST, MySQL/MariaDB SPATIAL) "
                   "преимущество пространственных индексов было бы значительным — это направление для "
                   "дальнейшей проверки."))

    # ------------------------------------------------------------- 9
    story.append(P("9. Репозиторий и инструкция запуска", H1))
    story.append(P("Структура репозитория: README.md, ddl/ (geo_schema.sql, geo_indexes.sql, nogeo_schema.sql, "
                   "nogeo_indexes.sql), generator/ (gigaChat_client.py, generate.py, make_municipalities.py, "
                   "load_db.py, run_benchmarks.py, run_forced_index.py, run_index_ablation.py, plots.py, "
                   "make_report.py, requirements.txt), data/ (source_dataset.xml, records.csv, reference.csv, "
                   "tables/*.csv, generation_stats.json), queries/ (params.json, geo/*.sql, nogeo/*.sql), "
                   "results/ (measurements.csv, summary.json, parity.json, forced_index.csv, index_ablation.csv, "
                   "plans/, figures/), db/ (wh40k_geo.duckdb, wh40k_nogeo.duckdb, load_meta.json), report.pdf."))
    story.append(Preformatted("""# 1. Зависимости
pip install -r generator/requirements.txt          # duckdb==2.0.1, requests, shapely, matplotlib, reportlab
# 2. Генерация (seed 20251214; GIGACHAT_AUTH_KEY — опционально)
export GIGACHAT_AUTH_KEY=...                       # ключ не коммитить
python generator/generate.py --seed 20251214 --total 50000
python generator/make_municipalities.py && cp data/municipalities.csv data/tables/municipality.csv
# 3. Сборка БД (DDL, загрузка, индексы, ANALYZE, CHECKPOINT, проверка FK)
python generator/load_db.py build
# 4. Замеры и планы
python generator/run_benchmarks.py                 # 13 запросов x (geo, nogeo) + планы
python generator/run_forced_index.py               # доп.: форсированный R-tree
python generator/run_index_ablation.py             # доп.: geo с R-tree / без
# 5. Графики и отчёт
export MPLCONFIGDIR=/tmp/mpl
python generator/plots.py && python generator/make_report.py""", MONO))
    story.append(P("Требования: Python ≥ 3.11, duckdb 2.0.1 (расширение spatial ставится автоматически при "
                   "первом INSTALL spatial, нужен доступ к extensions.duckdb.org). Для geo-соединений "
                   "обязательно <font face='DejaVuMono'>LOAD spatial; SET geometry_always_xy = true;</font>; "
                   "для nogeo расширение не загружается. Репозиторий проекта: "
                   "<link href='https://github.com/firey000/gigaAPI'>github.com/firey000/gigaAPI</link>."))

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print("report:", OUT, OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
