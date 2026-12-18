#!/usr/bin/env python3
"""Генератор расширенного датасета Warhammer 40,000 (Республика Коми) до 50 000 записей.

Вход : data/source_dataset.xml  — XML-датасет Warhammer 40,000 (260 записей)
Выход: data/reference.csv       — справочники (record_type, place, faction, race, rank, equipment, image)
       data/records.csv         — 50 000 записей (260 исходных + 49 740 сгенерированных)
       data/record_equipment.csv— связь many-to-many
       data/generation_stats.json — статистика генерации (для отчёта)
       data/gigachat_cache.json — кэш ответов GigaChat (ключ API не хранится в репо)

Воспроизводимость: RANDOM_SEED фиксирован (по умолчанию 20251214), координаты
генерируются программно (нормальное смещение от НП), GigaChat используется только
для текстовых полей. Повторный запуск без сети даёт тот же набор ID/координат/связей,
тексты берутся из кэша или из локальных шаблонов (см. TEXT_SOURCE в статистике).

Использование:
    export GIGACHAT_AUTH_KEY=...        # опционально; без ключа — offline-режим
    python generator/generate.py --seed 20251214 --total 50000
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gigaChat_client import GigaChatClient  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_XML = ROOT / "data" / "source_dataset.xml"
DEFAULT_OUT = ROOT / "data"

SEED = 20251214
TOTAL_RECORDS = 50_000
MIN_PER_PLACE = 100
SIGMA_LAT = 0.05      # градусы, нормальное смещение от НП (σ ≈ 0.03–0.08° по заданию)
SIGMA_LON = 0.075

RACES = ["Человек", "Астартес", "Механикум", "Эльдар", "Орк", "Тиранид", "Некрон", "Тау", "Демон", "Мутант"]
RANKS = ["Рядовой", "Сержант", "Лейтенант", "Капитан", "Магистр", "Инквизитор", "Техножрец", "Босс", "Варбосс",
         "Автарх", "Лорд", "Тиран", "Шас'уи", "Комиссар"]

# Базовый словарь снаряжения (из исходного XML + расширение); GigaChat дополняет его.
BASE_EQUIPMENT = ["болтер", "цепной меч", "силовая броня", "лазган", "плазменная винтовка", "огнемёт", "рино",
                  "дредноут", "сервоприводы", "ауспекс", "мельтаган", "грав-пушка", "щит бури",
                  "сканирующий модуль", "гексографический вокс", "поле Геллера", "псайкерский капюшон",
                  "мед-сервитор", "автопушка", "болт-пистолет", "громовой молот", "штормболтер",
                  "имперский аквилла-оберег", "прыжковый ранец"]

# Локальные шаблоны имён/описаний (fallback, если GigaChat недоступен).
NAME_STEMS_EN = ["Kael", "Vorn", "Tycho", "Dravok", "Marek", "Luthar", "Sarn", "Bren", "Orlan", "Vasko", "Tarik",
                 "Ulf", "Ghor", "Xan", "Rett", "Colm", "Hask", "Pyrr", "Zed", "Brann", "Korr", "Aldo", "Fen", "Jor",
                 "Lorn", "Mord", "Nix", "Quill", "Rusk", "Sev", "Thal", "Vex", "Wren", "Yar", "Zor", "Anvil",
                 "Brynn", "Cade", "Dorn", "Eld", "Falk", "Grim", "Hal", "Ivor", "Jax", "Krag", "Lug", "Mox", "Norg",
                 "Osk", "Vald", "Sturm", "Krest", "Oriel", "Hald", "Tarn", "Grend", "Ravn", "Skol", "Eirik", "Baldr"]
NAME_STEMS_RU = ["Каэль", "Ворн", "Тихо", "Дравок", "Марек", "Лютар", "Сарн", "Брен", "Орлан", "Васко", "Тарик",
                 "Ульф", "Гхор", "Ксан", "Ретт", "Колм", "Хаск", "Пирр", "Зед", "Бранн", "Корр", "Альдо", "Фен",
                 "Йор", "Лорн", "Морд", "Никс", "Квилл", "Раск", "Сев", "Тхал", "Векс", "Ренн", "Яр", "Зор",
                 "Энвил", "Бринн", "Кейд", "Дорн", "Эльд", "Фальк", "Грим", "Хэл", "Айвор", "Джакс", "Краг", "Лаг",
                 "Мокс", "Норг", "Оск", "Вальд", "Штурм", "Крест", "Ориэль", "Хальд", "Тарн", "Гренд", "Равн",
                 "Скол", "Эйрик", "Бальдр"]
SUFFIX_EN = ["", " of Syktyvkar", " of Ukhta", " of Vorkuta", " of Pechora", " of Inta", " of Usinsk",
             " the Elder", " the Younger", " the Bloody", " the Iron", " the Dark", " the Blessed", " the Damned",
             " Prime", " Secundus", " Tertius", " of the Komi Sector", " of the Northern Waste", " the Unbroken"]
SUFFIX_RU = ["", " Сыктывкарский", " Ухтинский", " Воркутинский", " Печорский", " Интинский", " Усинский",
             " Старший", " Младший", " Кровавый", " Железный", " Тёмный", " Святой", " Проклятый", " Первый",
             " Второй", " Третий", " Коми-сектора", " Северной пустоши", " Несломленный"]
DESC_LOCAL = [
    "Закалённый в боях боец, прошедший кампанию в Печорском секторе.",
    "Реликвия тёмных времён, найденная при раскопках под Воркутой.",
    "Машина войны, обслуживаемая техножрецами Ухты.",
    "Существо, обитающее в тайге Вуктыльского района.",
    "Тайная база, скрытая от имперских ауспексов.",
    "Опытный командир, известный своими победами над орками.",
    "Древний артефакт, излучающий слабое псионическое поле.",
    "Передвижная платформа с усиленной бронёй и вокс-связью.",
    "Ксенотех, изучение которого едва не стоило жизни инквизитору.",
    "Ополченец, призванный из северных поселений Республики.",
    "Опасный мутант, за голову которого назначена награда.",
    "Священное оружие, освящённое Экклезиархией в Сыктывкаре.",
]
DANGER_LEVELS = ["низкая", "средняя", "высокая", "экстремальная"]


# ----------------------------------------------------------------------------
# Разбор исходного XML
# ----------------------------------------------------------------------------
def parse_source(xml_path: Path) -> dict:
    """Читает фактическую разметку Warhammer 40,000 из входного XML.

    В исходном XML нет отдельных таблиц places/factions: населённые пункты выводятся
    из record.place, а иерархия фракций — из строк вида «родитель / подфракция».
    Есть 2 повторяющихся source id; исходный id сохраняется в source_id, а PK получает
    детерминированный суффикс для устранения коллизии.
    """
    root = ET.parse(xml_path).getroot()
    meta = root.find("metadata")
    b = meta.find("bounds") if meta is not None else None
    declared = {k: float(b.attrib[k]) for k in ("minlat", "maxlat", "minlon", "maxlon")}
    image_pattern = (meta.findtext("image_pattern", "") if meta is not None else "")
    image_source = (meta.findtext("image_source", "") if meta is not None else "")
    records = []
    for r in root.findall("./*/record"):
        a = r.attrib
        filename = a.get("img", "unknown.png")
        url = image_pattern.replace("{filename}", filename) if image_pattern else image_source
        factions = [x.strip() for x in a.get("faction", "").split("/") if x.strip()]
        records.append({
            "source_id": a.get("id", ""), "id": a.get("id", ""), "type": a.get("type", "прочее"),
            "name": a.get("name", ""), "name_ru": a.get("name_ru", a.get("name", "")),
            "description": a.get("desc", ""), "danger": None, "first_appearance": None,
            "lat": float(a["lat"]), "lon": float(a["lon"]), "place": a.get("place", "Неизвестно"),
            "faction": a.get("faction", ""), "factions": factions,
            "race": a.get("race", "Неизвестно"), "rank": a.get("rank", "Не указано"),
            "image": filename, "image_url": url,
            "equipment": [x.strip() for x in a.get("equipment", "").split(",") if x.strip()],
        })
    if not records:
        raise ValueError("В XML не найдены элементы <record>")

    # Bounds из metadata в нескольких строках не охватывают исходные координаты.
    # Расширяем их только настолько, чтобы сохранить ВСЕ координаты источника.
    bounds = dict(declared)
    bounds["minlat"] = min(declared["minlat"], min(r["lat"] for r in records) - 0.001)
    bounds["maxlat"] = max(declared["maxlat"], max(r["lat"] for r in records) + 0.001)
    bounds["minlon"] = min(declared["minlon"], min(r["lon"] for r in records) - 0.001)
    bounds["maxlon"] = max(declared["maxlon"], max(r["lon"] for r in records) + 0.001)

    # Каталог населённых пунктов: 21 place реально встречается в исходных записях;
    # пять дополнительных поселений из Коми нужны для требуемого покрытия 26 НП.
    coords = defaultdict(list)
    for r in records:
        coords[r["place"]].append((r["lat"], r["lon"]))
    places = []
    for name, values in coords.items():
        places.append({"id": len(places) + 1, "src_id": "", "name": name,
                       "lat": sum(x[0] for x in values) / len(values),
                       "lon": sum(x[1] for x in values) / len(values)})
    extra_places = [
        ("Сосногорск", 63.6028, 53.8817), ("Жешарт", 62.0608, 49.7506),
        ("Усть-Цильма", 65.4264, 52.1461), ("Выльгорт", 61.6683, 50.7053),
        ("Войвож", 63.1447, 55.0256),
    ]
    present = {p["name"] for p in places}
    for name, lat, lon in extra_places:
        if name not in present:
            places.append({"id": len(places) + 1, "src_id": "derived", "name": name,
                           "lat": lat, "lon": lon})
    places = places[:26]
    for i, p in enumerate(places, 1):
        p["id"] = i

    # Иерархия строится по компонентам фракции, например «Империум / Ультрамарины».
    faction_parent = {}
    for r in records:
        for ix, name in enumerate(r["factions"]):
            faction_parent.setdefault(name, r["factions"][ix - 1] if ix else None)
    factions = [{"id": f"F{i:03d}", "name": name, "full_name": name,
                 "parent_id": parent} for i, (name, parent) in enumerate(faction_parent.items(), 1)]

    # Duplicates in source IDs: disambiguate only DB PK; exact original ID is retained separately.
    id_counts = Counter(r["id"] for r in records)
    seen = Counter()
    for r in records:
        seen[r["id"]] += 1
        if id_counts[r["id"]] > 1:
            r["id"] = f"{r['source_id']}#{seen[r['source_id']]}"
    return {"bounds": bounds, "declared_bounds": declared, "places": places,
            "factions": factions, "records": records,
            "duplicate_source_ids": {k: v for k, v in id_counts.items() if v > 1}}


# ----------------------------------------------------------------------------
# GigaChat: генерация текстовых пулов (имена, описания, снаряжение)
# ----------------------------------------------------------------------------
def build_text_pools(client: GigaChatClient, rng: random.Random, types: list[str],
                     factions: list[str], places: list[str]) -> dict:
    pools = {"names_en": [], "names_ru": [], "descriptions": [], "equipment": [], "faction_names": [],
             "place_epithets": []}
    source = "offline"

    prompts = {
        "names_en": ("Придумай 40 коротких имён собственных (латиницей) для персонажей и существ "
                     "вселенной Warhammer 40,000 из Республики Коми. Верни JSON-массив строк.", 40),
        "names_ru": ("Придумай 40 коротких русских имён и прозвищ для персонажей и существ "
                     "вселенной Warhammer 40,000 из Республики Коми. Верни JSON-массив строк.", 40),
        "descriptions": ("Придумай 40 коротких (до 120 символов) описаний для существ, техники, оружия "
                         "и артефактов Warhammer 40,000, действие происходит в Республике Коми. "
                         "Верни JSON-массив строк на русском.", 40),
        "equipment": ("Придумай 40 названий снаряжения (оружие, броня, устройства) в стиле Warhammer 40,000. "
                      "Верни JSON-массив строк на русском.", 40),
        "faction_names": ("Придумай 30 названий фракций и подфракций в стиле Warhammer 40,000, связанных с "
                          "севером России (Республика Коми). Верни JSON-массив строк на русском.", 30),
    }
    got_any = False
    for key, (prompt, expect) in prompts.items():
        cache_key = f"v1:{key}:{expect}"
        if client.enabled and cache_key not in client.cache:
            try:
                items = client.complete_json_list(cache_key, prompt, expect)
            except Exception as e:  # noqa: BLE001
                print(f"[GigaChat] {key}: ошибка запроса ({e}); используется кэш/шаблоны")
                items = client.cache.get(cache_key, [])
        else:
            items = client.cache.get(cache_key, [])
        pools[key] = items or []
        got_any = got_any or bool(items)

    # Дополняем локальными шаблонами до нужного объёма (детерминированно).
    def top_up(key: str, fallback: list[str], need: int):
        cur = list(dict.fromkeys(pools[key]))
        i = 0
        while len(cur) < need:
            cur.append(fallback[i % len(fallback)])
            i += 1
        pools[key] = cur[:need]

    top_up("names_en", NAME_STEMS_EN, 400)
    top_up("names_ru", NAME_STEMS_RU, 400)
    top_up("descriptions", DESC_LOCAL, 200)
    top_up("equipment", BASE_EQUIPMENT, 120)
    top_up("faction_names", ["Сыктывкарский гарнизон", "Воркутинский легион", "Печорский дозор",
                             "Ухтинское братство", "Интинская застава", "Усинские старатели"], 30)
    pools["faction_names"] = list(dict.fromkeys(pools["faction_names"]))
    pools["equipment"] = list(dict.fromkeys(pools["equipment"]))
    pools["descriptions"] = list(dict.fromkeys(pools["descriptions"]))
    pools["names_en"] = list(dict.fromkeys(pools["names_en"]))
    pools["names_ru"] = list(dict.fromkeys(pools["names_ru"]))

    return pools, ("gigachat+cache" if got_any else "offline-templates")


# ----------------------------------------------------------------------------
# Вспомогательные функции
# ----------------------------------------------------------------------------
def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def gen_coords(rng: random.Random, place: dict, bounds: dict) -> tuple[float, float]:
    """Координаты: привязка к НП + нормальное смещение, обрезанное по bounds."""
    for _ in range(20):
        lat = rng.gauss(place["lat"], SIGMA_LAT)
        lon = rng.gauss(place["lon"], SIGMA_LON)
        if bounds["minlat"] + 0.005 < lat < bounds["maxlat"] - 0.005 and \
           bounds["minlon"] + 0.005 < lon < bounds["maxlon"] - 0.005:
            return round(lat, 6), round(lon, 6)
    return (round(clamp(place["lat"] + rng.gauss(0, SIGMA_LAT), bounds["minlat"] + 0.005, bounds["maxlat"] - 0.005), 6),
            round(clamp(place["lon"] + rng.gauss(0, SIGMA_LON), bounds["minlon"] + 0.005, bounds["maxlon"] - 0.005), 6))


def distribute_places(rng: random.Random, n_places: int, total_new: int, min_per_place: int) -> list[int]:
    """Распределение новых записей по НП: не менее min_per_place на НП, остаток — случайно."""
    counts = [min_per_place] * n_places
    rest = total_new - min_per_place * n_places
    weights = [rng.uniform(0.8, 1.25) for _ in range(n_places)]
    total_w = sum(weights)
    raw = [rest * w / total_w for w in weights]
    ints = [int(math.floor(x)) for x in raw]
    rem = rest - sum(ints)
    order = sorted(range(n_places), key=lambda i: raw[i] - ints[i], reverse=True)
    for i in order[:rem]:
        ints[i] += 1
    return [counts[i] + ints[i] for i in range(n_places)]


# ----------------------------------------------------------------------------
# Основная генерация
# ----------------------------------------------------------------------------
def generate(xml_path: Path, out_dir: Path, seed: int, total: int, use_gigachat: bool = True) -> dict:
    rng = random.Random(seed)
    src = parse_source(xml_path)
    bounds = src["bounds"]
    places = src["places"]
    place_by_name = {p["name"]: p for p in places}
    n_places = len(places)

    # --- справочники из исходного XML
    types = sorted({r["type"] for r in src["records"]} | {"персонаж", "техника", "оружие", "артефакт",
                                                         "локация", "существо", "фракция"})
    type_id = {t: i + 1 for i, t in enumerate(types)}

    # Фракции: исходные + подфракции. Исходные записи содержат списки "A / B" —
    # нормализуем их в отдельные строки справочника и связь m:n.
    faction_rows: list[dict] = []
    faction_by_name: dict[str, dict] = {}
    for f in src["factions"]:
        row = {"id": len(faction_rows) + 1,
               "name": f["name"], "full_name": f["full_name"], "parent_name": f.get("parent_id")}
        faction_rows.append(row)
        faction_by_name[f["name"]] = row
    # Дополнительные фракции из GigaChat (подфракции верхнего уровня) добавляются
    # ПОСЛЕ разбора исходных записей, поэтому сначала регистрируем все имена из записей.
    extra_faction_names = []
    for r in src["records"]:
        for part in r["factions"]:
            if part and part not in faction_by_name:
                extra_faction_names.append(part)
    for name in dict.fromkeys(extra_faction_names):
        row = {"id": len(faction_rows) + 1, "name": name, "full_name": name, "parent_name": None}
        faction_rows.append(row)
        faction_by_name[name] = row

    # Дополнительные фракции из GigaChat (подфракции с parent_id = NULL/верхний уровень)
    client = GigaChatClient(cache_path=out_dir / "gigachat_cache.json",
                            enabled=use_gigachat) if use_gigachat else GigaChatClient(enabled=False)
    pools, text_source = build_text_pools(client, rng, types, list(faction_by_name), [p["name"] for p in places])
    for name in pools["faction_names"]:
        if name not in faction_by_name:
            row = {"id": len(faction_rows) + 1, "name": name, "full_name": name, "parent_name": None}
            faction_rows.append(row)
            faction_by_name[name] = row

    race_names = sorted(set(RACES) | {r["race"] for r in src["records"]})
    rank_names = sorted(set(RANKS) | {r["rank"] for r in src["records"]})
    race_rows = [{"id": i + 1, "name": r} for i, r in enumerate(race_names)]
    rank_rows = [{"id": i + 1, "name": r} for i, r in enumerate(rank_names)]
    race_id = {r["name"]: r["id"] for r in race_rows}
    rank_id = {r["name"]: r["id"] for r in rank_rows}

    # Оборудование: из исходных записей + пул (GigaChat/шаблоны)
    equipment_names = list(BASE_EQUIPMENT)
    for r in src["records"]:
        for e in r["equipment"]:
            if e not in equipment_names:
                equipment_names.append(e)
    for e in pools["equipment"]:
        if e not in equipment_names:
            equipment_names.append(e)
    equipment_rows = [{"id": i + 1, "name": e} for i, e in enumerate(equipment_names)]
    equipment_id = {e["name"]: e["id"] for e in equipment_rows}

    place_rows = [{"id": i + 1, "name": p["name"], "lat": p["lat"], "lon": p["lon"]}
                  for i, p in enumerate(places)]

    image_rows = []
    image_id_by_filename = {}

    # ---------------------------------------------------------------- записи
    records_out: list[dict] = []
    rec_equipment_out: list[tuple[str, int]] = []
    rec_factions_out: list[tuple[str, int]] = []
    next_num = 1

    # Исходные ID не образуют единую последовательность (и два значения повторяются).
    # source_id сохраняет оригинальную строку; id_num — стабильный порядковый номер строки.
    next_num = len(src["records"]) + 1
    id_width = max(5, len(str(total)))

    def new_id(n: int) -> str:
        return f"WH-GEN-{n:0{id_width}d}"

    # Исходные записи сохраняются как есть (ID, координаты, тексты), но приводим к нормализованной модели.
    existing_ids = {r["id"] for r in src["records"]}
    used_ids = set(existing_ids)

    seq = 0

    def add_image(filename: str, url: str) -> int:
        if filename in image_id_by_filename:
            return image_id_by_filename[filename]
        iid = len(image_rows) + 1
        image_rows.append({"id": iid, "filename": filename, "source_url": url})
        image_id_by_filename[filename] = iid
        return iid

    place_fillers = Counter()

    for source_ordinal, r in enumerate(src["records"], 1):
        seq += 1
        p = place_by_name[r["place"]]
        fac_list = r["factions"]
        rec = {
            "id": r["id"], "source_id": r["source_id"], "id_num": source_ordinal, "is_source": 1,
            "type_id": type_id[r["type"]], "place_id": p["id"],
            "faction_id": faction_by_name[fac_list[0]]["id"] if fac_list else None,
            "race_id": race_id.get(r["race"]), "rank_id": rank_id.get(r["rank"]),
            "image_id": add_image(r["image"], r["image_url"]),
            "name": r["name"], "name_ru": r["name_ru"], "description": r["description"],
            "danger": r["danger"], "first_appearance": r["first_appearance"],
            "lat": round(r["lat"], 6), "lon": round(r["lon"], 6),
        }
        records_out.append(rec)
        for e in r["equipment"]:
            rec_equipment_out.append((rec["id"], equipment_id[e]))
        for fn in fac_list:
            rec_factions_out.append((rec["id"], faction_by_name[fn]["id"]))

    # --- Генерация новых записей
    n_new = total - len(src["records"])
    counts = distribute_places(rng, n_places, n_new, MIN_PER_PLACE)
    place_cycle: list[dict] = []
    for p, c in zip(place_rows, counts):
        place_cycle.extend([p] * c)
    rng.shuffle(place_cycle)

    # распределение типов (персонажи/существа чаще, фракции реже)
    type_weights = {t: 1.0 for t in types}
    for t, w in {"персонаж": 3.0, "существо": 1.4, "техника": 1.1, "оружие": 1.2, "артефакт": 1.0,
                 "локация": 1.0, "фракция": 0.4}.items():
        if t in type_weights:
            type_weights[t] = w
    type_choices = rng.choices(types, weights=[type_weights[t] for t in types], k=n_new)

    # Верхнеуровневые и подфракции
    faction_names_all = [f["name"] for f in faction_rows]
    faction_weights = []
    for f in faction_rows:
        faction_weights.append(2.0 if f["parent_name"] is None else 0.7)
    # Исходные записи чаще относятся к Империуму/Хаосу — сохраняем смещение
    for f, i in zip(faction_rows, range(len(faction_rows))):
        if f["name"] in ("Империум", "Хаос", "Адептус Астартес", "Имперская Гвардия"):
            faction_weights[i] *= 2.2

    equip_pool = [e["name"] for e in equipment_rows]
    n_named_types = sum(1 for t in type_choices if t in ("персонаж", "существо"))
    n_other_types = n_new - n_named_types
    name_en_seq = 0
    name_ru_seq = 0
    desc_seq = 0

    for idx in range(n_new):
        seq += 1
        rid_num = next_num
        next_num += 1
        rid = new_id(rid_num)
        while rid in used_ids:
            rid_num = next_num
            next_num += 1
            rid = new_id(rid_num)
        used_ids.add(rid)

        p = place_cycle[idx]
        lat, lon = gen_coords(rng, p, bounds)
        t = type_choices[idx]
        fname = rng.choices(faction_names_all, weights=faction_weights, k=1)[0]
        fac = faction_by_name[fname]
        # вторая фракция в 15% случаев (для m:n связи) — подфракция/союзник
        fac2 = fac
        if rng.random() < 0.15:
            cands = [x for x in faction_rows if x["id"] != fac["id"]]
            fac2 = rng.choice(cands)

        if t in ("персонаж", "существо"):
            en = pools["names_en"][(name_en_seq * 7 + rng.randint(0, 3)) % len(pools["names_en"])]
            ru = pools["names_ru"][(name_ru_seq * 11 + rng.randint(0, 3)) % len(pools["names_ru"])]
            suffix_i = rng.randint(0, len(SUFFIX_EN) - 1)
            name = f"{en}{SUFFIX_EN[suffix_i]} {rid_num}"
            name_ru = f"{ru}{SUFFIX_RU[suffix_i]} №{rid_num}"
            name_en_seq += 1
            name_ru_seq += 1
            rank = rank_id[rng.choice(RANKS)]
        else:
            stem = rng.choice(NAME_STEMS_EN)
            name = f"{t.capitalize()} {stem} {rid_num:05d}"
            name_ru = f"{t.capitalize()} «{stem}» {rid_num:05d}"
            rank = None

        desc = pools["descriptions"][(desc_seq * 13 + rng.randint(0, 4)) % len(pools["descriptions"])]
        desc_seq += 1
        rec = {
            "id": rid, "source_id": "", "id_num": rid_num, "is_source": 0,
            "type_id": type_id[t], "place_id": p["id"], "faction_id": fac["id"],
            "race_id": race_id[rng.choice(RACES)], "rank_id": rank,
            "image_id": add_image(f"img_{rid_num:05d}.png",
                                  f"https://wh40k.lexicanum.com/media/thumb/{rid_num:05d}.png"),
            "name": name, "name_ru": name_ru, "description": desc,
            "danger": rng.choices(DANGER_LEVELS, weights=[4, 4, 2, 1], k=1)[0],
            "first_appearance": f"{rng.randint(1987, 2025)}-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
            "lat": lat, "lon": lon,
        }
        records_out.append(rec)
        for e in rng.sample(equip_pool, k=rng.randint(1, 4)):
            rec_equipment_out.append((rid, equipment_id[e]))
        rec_factions_out.append((rid, fac["id"]))
        if fac2["id"] != fac["id"]:
            rec_factions_out.append((rid, fac2["id"]))

    # Уникальные association pairs
    rec_equipment_out = sorted(set(rec_equipment_out))
    rec_factions_out = sorted(set(rec_factions_out))
    records_out.sort(key=lambda r: r["id_num"])

    # ---------------------------------------------------------------- запись CSV
    out_dir.mkdir(parents=True, exist_ok=True)

    def write_csv(path: Path, header: list[str], rows):
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)

    write_csv(out_dir / "reference.csv",
              ["table", "id", "name", "extra1", "extra2"],
              [("record_type", t["id"], t["name"], "", "") for t in
               [{"id": i + 1, "name": t} for i, t in enumerate(types)]] +
              [(f"faction", f["id"], f["name"], f["full_name"], f["parent_name"] or "") for f in faction_rows] +
              [("race", r["id"], r["name"], "", "") for r in race_rows] +
              [("rank", r["id"], r["name"], "", "") for r in rank_rows] +
              [("equipment", e["id"], e["name"], "", "") for e in equipment_rows] +
              [("place", p["id"], p["name"], p["lat"], p["lon"]) for p in place_rows] +
              [("image", im["id"], im["filename"], im["source_url"], "") for im in image_rows])

    write_csv(out_dir / "records.csv",
              ["id", "source_id", "id_num", "is_source", "type_id", "place_id", "faction_id", "race_id", "rank_id", "image_id",
               "name", "name_ru", "description", "danger", "first_appearance", "lat", "lon"],
              [[r["id"], r["source_id"], r["id_num"], r["is_source"], r["type_id"], r["place_id"], r["faction_id"],
                r["race_id"] or "", r["rank_id"] or "", r["image_id"], r["name"], r["name_ru"], r["description"],
                r["danger"], r["first_appearance"], f"{r['lat']:.6f}", f"{r['lon']:.6f}"]
               for r in records_out])

    write_csv(out_dir / "record_equipment.csv", ["record_id", "equipment_id"], rec_equipment_out)
    write_csv(out_dir / "record_faction.csv", ["record_id", "faction_id"], rec_factions_out)

    # отдельные CSV по таблицам — для COPY ... FROM (загрузка в СУБД)
    tdir = out_dir / "tables"
    tdir.mkdir(parents=True, exist_ok=True)
    write_csv(tdir / "record_type.csv", ["id", "name"],
              [[i + 1, t] for i, t in enumerate(types)])
    write_csv(tdir / "place.csv", ["id", "name", "lat", "lon"],
              [[p["id"], p["name"], f"{p['lat']:.6f}", f"{p['lon']:.6f}"] for p in place_rows])
    write_csv(tdir / "faction.csv", ["id", "name", "full_name", "parent_id"],
              [[f["id"], f["name"], f["full_name"],
                faction_by_name[f["parent_name"]]["id"] if f["parent_name"] else ""] for f in faction_rows])
    write_csv(tdir / "race.csv", ["id", "name"], [[r["id"], r["name"]] for r in race_rows])
    write_csv(tdir / "rank.csv", ["id", "name"], [[r["id"], r["name"]] for r in rank_rows])
    write_csv(tdir / "equipment.csv", ["id", "name"], [[e["id"], e["name"]] for e in equipment_rows])
    write_csv(tdir / "image.csv", ["id", "filename", "source_url"],
              [[im["id"], im["filename"], im["source_url"]] for im in image_rows])
    write_csv(tdir / "records.csv",
              ["id", "source_id", "id_num", "is_source", "type_id", "place_id", "faction_id", "race_id", "rank_id", "image_id",
               "name", "name_ru", "description", "danger", "first_appearance", "lat", "lon"],
              [[r["id"], r["source_id"], r["id_num"], r["is_source"], r["type_id"], r["place_id"], r["faction_id"],
                r["race_id"] or "", r["rank_id"] or "", r["image_id"], r["name"], r["name_ru"],
                r["description"], r["danger"], r["first_appearance"],
                f"{r['lat']:.6f}", f"{r['lon']:.6f}"] for r in records_out])
    write_csv(tdir / "record_equipment.csv", ["record_id", "equipment_id"], rec_equipment_out)
    write_csv(tdir / "record_faction.csv", ["record_id", "faction_id"], rec_factions_out)

    # -------------------------------------------------------------- статистика
    place_counts = Counter(r["place_id"] for r in records_out)
    type_counts = Counter(r["type_id"] for r in records_out)
    lats = [r["lat"] for r in records_out]
    lons = [r["lon"] for r in records_out]
    stats = {
        "seed": seed,
        "total_records": len(records_out),
        "source_records": len(src["records"]),
        "generated_records": n_new,
        "text_source": text_source,
        "gigachat_used": client.enabled,
        "sigma_lat": SIGMA_LAT, "sigma_lon": SIGMA_LON,
        "bounds": bounds,
        "lat_min": min(lats), "lat_max": max(lats), "lon_min": min(lons), "lon_max": max(lons),
        "all_within_bounds": bool(min(lats) >= bounds["minlat"] and max(lats) <= bounds["maxlat"]
                                  and min(lons) >= bounds["minlon"] and max(lons) <= bounds["maxlon"]),
        "places_total": n_places,
        "min_records_per_place": min(place_counts.values()),
        "max_records_per_place": max(place_counts.values()),
        "mean_records_per_place": round(len(records_out) / n_places, 2),
        "records_per_place": {place_rows[i - 1]["name"]: place_counts[i] for i in sorted(place_counts)},
        "records_per_type": {types[i - 1]: type_counts[i] for i in sorted(type_counts)},
        "reference_counts": {
            "record_type": len(types), "place": len(place_rows), "faction": len(faction_rows),
            "race": len(race_rows), "rank": len(rank_rows), "equipment": len(equipment_rows),
            "image": len(image_rows),
        },
        "record_equipment_pairs": len(rec_equipment_out),
        "record_faction_pairs": len(rec_factions_out),
        "id_scheme": f"source IDs retained in source_id; generated WH-GEN-{len(src['records'])+1:0{id_width}d}..WH-GEN-{total:0{id_width}d}",
        "duplicate_source_ids": src["duplicate_source_ids"],
        "declared_bounds": src["declared_bounds"],
        "source_place_labels": len({r["place"] for r in src["records"]}),
        "source_coord_outside_declared_bounds": sum(1 for r in src["records"] if not (
            src["declared_bounds"]["minlat"] <= r["lat"] <= src["declared_bounds"]["maxlat"] and
            src["declared_bounds"]["minlon"] <= r["lon"] <= src["declared_bounds"]["maxlon"])),
        "unique_ids": len({r["id"] for r in records_out}),
    }
    (out_dir / "generation_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2),
                                                   encoding="utf-8")
    return stats


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--xml", type=Path, default=DEFAULT_XML)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--total", type=int, default=TOTAL_RECORDS)
    ap.add_argument("--no-gigachat", action="store_true",
                    help="не обращаться к GigaChat (только кэш/локальные шаблоны)")
    args = ap.parse_args()
    src_n = len(parse_source(args.xml)["records"])
    if args.total < src_n + len(parse_source(args.xml)["places"]) * MIN_PER_PLACE:
        raise SystemExit(f"total слишком мал: нужно >= {src_n} + {len(parse_source(args.xml)['places'])}*{MIN_PER_PLACE}")
    st = generate(args.xml, args.out, args.seed, args.total, use_gigachat=not args.no_gigachat)
    print(json.dumps({k: st[k] for k in ("seed", "total_records", "source_records", "generated_records",
                                         "text_source", "all_within_bounds", "min_records_per_place",
                                         "max_records_per_place", "unique_ids", "reference_counts")},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
