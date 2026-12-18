# Warhammer 40,000 XML → DuckDB + Spatial

**Студент:** Данил Михайлов  
**СУБД:** DuckDB 2.0.1 + расширение `spatial`  
**Репозиторий проекта:** [github.com/firey000/gigaAPI](https://github.com/firey000/gigaAPI)  
**Seed генерации:** `20251214`  
**Датасет:** Warhammer 40,000, XML (`data/source_dataset.xml`)

## Задача

Сохранить исходные записи Warhammer 40,000 из XML, скриптом увеличить набор до 50 000 строк, спроектировать нормализованную схему 3НФ и сравнить две логически одинаковые базы: `geo` (GEOMETRY + R-tree) и `nogeo` (DOUBLE координаты + B-tree). Проект содержит исходный XML, генератор, DDL, CSV, обе базы DuckDB, SQL-запросы, замеры/планы и отчёт `report.pdf`.

## Особенности исходного XML

- В XML 260 записей в четырёх разделах, с шестью исходными типами. Значения `place` встречаются для 21 населённого пункта; для покрытия требуемых 26 НП каталог дополнен пятью справочными населёнными пунктами: Сосногорск, Жешарт, Усть-Цильма, Выльгорт, Войвож.
- Метаданные заявляют границы lat 59.6–67.5°, lon 47.94–64.03°, но 10 координат записей выходят за них. Исходные координаты сохранены, поэтому effective bounds расширены до lat 59.5835–67.5222°, lon 47.94–64.0477° и отражены в DDL/CHECK.
- В метаданных XML указана лицензия CC BY-NC-SA 4.0; набор нормализован и расширен скриптами проекта.
- Два значения ID повторяются (`WH-VH-002`, `WH-VH-003`). Точное исходное значение хранится в `source_id`; для четырёх конфликтующих строк внутренний ключ `record.id` получает суффикс `#1`/`#2`. Другие исходные ID сохраняются без изменений.
- Новые ID: `WH-GEN-00261`–`WH-GEN-50000`. В источнике отсутствуют `danger` и `first_appearance`; эти nullable-поля у исходных записей оставлены пустыми.
- Исходный XML не содержит отдельного каталога населённых пунктов, справочника фракций или муниципальных полигонов. Фракции нормализуются из строк «родитель / подфракция», а полигоны Вороного для Q09 создаются программно.

## Структура проекта

```text
README.md, report.pdf
data/source_dataset.xml       входной XML-датасет
 data/*.csv                   выгрузки генератора и статистика
 data/tables/*.csv            CSV для построения таблиц
 ddl/                         схемы и индексы geo/nogeo
 generator/                   генерация, загрузка, бенчмарки, графики, отчёт, setup_vm.sh
 queries/geo/, queries/nogeo/  сопоставимые SQL-запросы
 results/                     замеры, планы, сводки и графики
 db/                          wh40k_geo.duckdb, wh40k_nogeo.duckdb
```

## GigaChat: для чего нужен ключ и где его взять

Ключ **не нужен для DuckDB**. Он нужен генератору только для пакетного создания текстовых пулов новых записей (имена, описания, названия оборудования/фракций) через GigaChat API. Это несколько обращений к API на генерацию пулов, а не отдельный запрос для каждой из 49 740 строк. Ответы кэшируются в `data/gigachat_cache.json`; исходные тексты не меняются, координаты всегда генерируются локально Python-кодом с фиксированным seed.

Получение ключа: войти на [developers.sber.ru](https://developers.sber.ru/) → создать/открыть проект **GigaChat API** → **Настройки API** → **Получить ключ**. Сохранить именно **Authorization Key** (не краткоживущий access token). Официальные инструкции: [быстрый старт](https://developers.sber.ru/docs/ru/gigachat/quickstart/ind-using-api), [API reference](https://developers.sber.ru/docs/ru/gigachat/api/reference/rest/gigachat-api). Ключ не отправлять в чат, не добавлять в код и репозиторий.

В текущей сборке ключ не задан — `generation_stats.json` указывает `text_source = offline-templates`; генератор штатно использует локальные шаблоны. Чтобы применить ключ в Linux-сессии, вводите его скрыто:

```bash
read -rsp 'GigaChat Authorization Key: ' GIGACHAT_AUTH_KEY; echo
export GIGACHAT_AUTH_KEY
```

## Установка на Linux VM

DuckDB в этом проекте — **встраиваемая библиотека**, а не отдельный серверный демон. Базы данных хранятся в файлах `.duckdb`; Python-скрипты создают и используют их. Ниже команды для Ubuntu/Debian:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip fonts-dejavu-core
# клонировать/скопировать проект на ВМ, затем перейти в корень проекта
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r generator/requirements.txt

# Установка Spatial extension (нужен интернет при первом запуске)
python - <<'PY'
import duckdb
c = duckdb.connect()
c.execute('INSTALL spatial')
c.execute('LOAD spatial')
print('DuckDB', duckdb.__version__, 'Spatial OK')
PY

# Для использования GigaChat: задать GIGACHAT_AUTH_KEY (см. выше)
python generator/generate.py --xml data/source_dataset.xml --seed 20251214 --total 50000
python generator/make_municipalities.py
cp data/municipalities.csv data/tables/municipality.csv
python generator/load_db.py build
python generator/run_benchmarks.py
python generator/run_forced_index.py       # дополнительный эксперимент
python generator/run_index_ablation.py     # geo с R-tree и без него
export MPLCONFIGDIR=/tmp/mpl
python generator/plots.py
python generator/make_report.py
```

Если GigaChat API не настроен, генерация всё равно завершится с локальными шаблонами. Секрет хранить только в переменной окружения или менеджере секретов ВМ; не писать его в команду с открытым значением, `.py`, `.sql` или README. Для автоматизации установки окружения и пересборки обеих БД из корня проекта можно использовать `bash generator/setup_vm.sh`; с `--full` скрипт также запускает бенчмарки, строит графики и PDF. При TLS-ошибке установите корневые сертификаты, не отключайте проверку TLS без необходимости.

## Схема и запросы

Справочники: `record_type`, `place`, `faction` (иерархия `parent_id`), `race`, `rank`, `equipment`, `image`; основная таблица `record`; связи many-to-many `record_faction` и `record_equipment`; `municipality`. PK/FK/CHECK заданы в DDL. Отличие вариантов: GEOMETRY + R-tree против числовых lat/lon + B-tree/ART.

Выполнены 10 логических запросов: радиус 10/50/100 км, KNN 10/100, bbox, KNN с фильтрами, агрегация в радиусе, ближайшее НП, сетка плотности, top-N НП, муниципальный spatial join (bbox approximation в nogeo), комбинированный фильтр/сортировка/LIMIT. Параметры одинаковы (`queries/params.json`), планы `EXPLAIN` и `EXPLAIN ANALYZE` лежат в `results/plans/`.

## Результаты

Протокол: отдельный первый запуск `cold`, затем 2 прогрева и 5 замеров; время включает `execute()` + `fetchall()`. Ниже медианы текущего окружения (DuckDB 2.0.1, 50 000 строк). Во всех 13 вариантах geo/nogeo совпало число строк. Q09 возвращает по 26 муниципалитетов, но суммарные количества различаются: bbox-приближение перекрывает полигоны и считает некоторые точки несколько раз.

| Запрос | Строк | Geo, мс | NoGeo, мс | NoGeo / Geo |
|---|---:|---:|---:|---:|
| Q01  радиус 50 км | 6 126 | 28.74 | 14.43 | 0.50 |
| Q01  радиус 10 км | 2 883 | 313.76 | 9.07 | 0.03 |
| Q01  радиус 100 км | 16 333 | 37.08 | 41.40 | 1.12 |
| Q02  KNN 10 | 10 | 9.57 | 8.76 | 0.92 |
| Q02  KNN 100 | 100 | 13.00 | 10.53 | 0.81 |
| Q03  bbox | 3 940 | 324.67 | 6.31 | 0.02 |
| Q04  KNN + фильтры | 20 | 11.12 | 10.24 | 0.92 |
| Q05  агрегация | 72 | 13.01 | 9.01 | 0.69 |
| Q06  ближайшее НП | 50 000 | 110.05 | 149.66 | 1.36 |
| Q07  сетка плотности | 10 | 6.11 | 2.54 | 0.42 |
| Q08  top-N НП | 10 | 2.54 | 2.23 | 0.88 |
| Q09  муниципалитеты | 26 | 82.71 | 19.45 | 0.24 |
| Q10  комбинированный | 20 | 12.36 | 9.88 | 0.80 |

| Вариант | Загрузка, с | Индексы, с | Размер БД, МБ |
|---|---:|---:|---:|
| geo | 2.18 | 0.29 | 39.76 |
| nogeo | 2.00 | 0.43 | 42.26 |
На этой выборке DuckDB 2.0.1 выбрал R-tree для Q01_10km, Q03 и Q09; индексный план по нескольким колонкам оказался медленнее последовательного сканирования. Это вывод для конкретной версии, объёма и формы данных; дополнительные эксперименты — `results/forced_index.csv` и `results/index_ablation.csv`.

## Артефакты

- `report.pdf` — отчёт с ER-диаграммой, описанием генерации/DDL, измерениями, планами и выводами.
- `results/measurements.csv`, `summary.json`, `parity.json` — сырые замеры и сводки.
- `results/figures/` — ER-диаграмма, график времени, карта точек.
- `db/load_meta.json` — размеры и времена загрузки, число строк, проверки FK.


## Примечание к загрузке CSV (COPY FROM)

Все входные CSV загружаются оператором DuckDB `COPY ... FROM 'file.csv'` с заголовком и пустыми значениями как `NULL`. Таблицы без преобразований копируются напрямую в целевые таблицы; для `place`, `faction`, `record`, `municipality` данные сначала копируются во временные staging-таблицы. Затем `INSERT ... SELECT` преобразует координаты в `GEOMETRY`, WKT в геометрию муниципалитета, пустые поля в `NULL`/DATE и загружает self-FK `faction` в два прохода. Логика данных и запроса не меняется; при пересборке заново измеряется время загрузки.
