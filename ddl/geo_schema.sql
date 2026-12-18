-- ============================================================================
-- Warhammer 40,000 / Республика Коми — схема БД (3НФ), вариант DATASET_GEO
-- СУБД: DuckDB 2.0.1 + расширение spatial (GEOMETRY, R-tree индексы)
-- ============================================================================
-- Особенности DuckDB:
--   * Перед работой обязательно: LOAD spatial; SET geometry_always_xy = true;
--     (в DuckDB 2.0 axis order по умолчанию [LAT, LON], поэтому включаем XY)
--   * GEOMETRY хранится без SRID (DuckDB spatial не хранит SRID в столбце):
--     координаты — WGS84, порядок (X=lon, Y=lat). Проверка диапазона — через
--     CHECK-ограничения на ST_X/ST_Y.
--   * Транзакции DDL нет (каждый оператор автокоммитится), FOREIGN KEY и
--     CHECK в DuckDB 2.0 поддерживаются при вставке (enforced).
--   * R-tree индекс: CREATE INDEX ... USING RTREE(geom). Используется для
--     ST_DWithin / ST_Intersects с константной геометрией (см. планы в отчёте).
-- ============================================================================

LOAD spatial;
SET geometry_always_xy = true;

-- ---------------------------------------------------------------- справочники
CREATE TABLE IF NOT EXISTS record_type (
    id      INTEGER PRIMARY KEY,
    name    VARCHAR NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS place (
    id       INTEGER PRIMARY KEY,
    name     VARCHAR NOT NULL UNIQUE,
    lat      DOUBLE  NOT NULL,
    lon      DOUBLE  NOT NULL,
    geom     GEOMETRY NOT NULL,
    CONSTRAINT chk_place_lat CHECK (lat BETWEEN 59.5835 AND 67.5222),
    CONSTRAINT chk_place_lon CHECK (lon BETWEEN 47.94 AND 64.0477),
    CONSTRAINT chk_place_geom CHECK (ST_X(geom) BETWEEN 47.94 AND 64.0477
                                 AND ST_Y(geom) BETWEEN 59.5835 AND 67.5222)
);

-- Фракции и подфракции: иерархия через parent_id (self-reference)
CREATE TABLE IF NOT EXISTS faction (
    id        INTEGER PRIMARY KEY,
    name      VARCHAR NOT NULL UNIQUE,
    full_name VARCHAR NOT NULL,
    parent_id INTEGER,
    CONSTRAINT fk_faction_parent FOREIGN KEY (parent_id) REFERENCES faction(id)
);

CREATE TABLE IF NOT EXISTS race (
    id    INTEGER PRIMARY KEY,
    name  VARCHAR NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS rank (
    id    INTEGER PRIMARY KEY,
    name  VARCHAR NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS equipment (
    id    INTEGER PRIMARY KEY,
    name  VARCHAR NOT NULL UNIQUE
);

-- image не хранит бинарных данных: только имя файла и URL источника
CREATE TABLE IF NOT EXISTS image (
    id         INTEGER PRIMARY KEY,
    filename   VARCHAR NOT NULL UNIQUE,
    source_url VARCHAR NOT NULL
);

-- ------------------------------------------------------------- основная таблица
CREATE TABLE IF NOT EXISTS record (
    id               VARCHAR PRIMARY KEY,          -- source ID (or disambiguated) / generated WH-GEN-*
    source_id        VARCHAR,                       -- exact ID from source XML (not unique in source)
    type_id          INTEGER NOT NULL,
    place_id         INTEGER NOT NULL,
    faction_id       INTEGER,                      -- основная фракция; полный набор — record_faction
    race_id          INTEGER,
    rank_id          INTEGER,
    image_id         INTEGER,
    name             VARCHAR NOT NULL,
    name_ru          VARCHAR NOT NULL,
    description      VARCHAR NOT NULL,
    danger           VARCHAR,
    first_appearance DATE,
    lat              DOUBLE NOT NULL,              -- денормализованные координаты (равны geom)
    lon              DOUBLE NOT NULL,
    geom             GEOMETRY NOT NULL,            -- POINT (lon lat), WGS84
    CONSTRAINT fk_record_type    FOREIGN KEY (type_id)    REFERENCES record_type(id),
    CONSTRAINT fk_record_place   FOREIGN KEY (place_id)   REFERENCES place(id),
    CONSTRAINT fk_record_faction FOREIGN KEY (faction_id) REFERENCES faction(id),
    CONSTRAINT fk_record_race    FOREIGN KEY (race_id)    REFERENCES race(id),
    CONSTRAINT fk_record_rank    FOREIGN KEY (rank_id)    REFERENCES rank(id),
    CONSTRAINT fk_record_image   FOREIGN KEY (image_id)   REFERENCES image(id),
    CONSTRAINT chk_record_lat  CHECK (lat BETWEEN 59.5835 AND 67.5222),
    CONSTRAINT chk_record_lon  CHECK (lon BETWEEN 47.94 AND 64.0477),
    CONSTRAINT chk_record_geom CHECK (ST_X(geom) BETWEEN 47.94 AND 64.0477
                                  AND ST_Y(geom) BETWEEN 59.5835 AND 67.5222),
    CONSTRAINT chk_danger CHECK (danger IN ('низкая', 'средняя', 'высокая', 'экстремальная'))
);

-- ------------------------------------------- связи многие-ко-многим (3НФ)
CREATE TABLE IF NOT EXISTS record_faction (
    record_id  VARCHAR NOT NULL,
    faction_id INTEGER NOT NULL,
    PRIMARY KEY (record_id, faction_id),
    CONSTRAINT fk_rf_record  FOREIGN KEY (record_id)  REFERENCES record(id),
    CONSTRAINT fk_rf_faction FOREIGN KEY (faction_id) REFERENCES faction(id)
);

CREATE TABLE IF NOT EXISTS record_equipment (
    record_id    VARCHAR NOT NULL,
    equipment_id INTEGER NOT NULL,
    PRIMARY KEY (record_id, equipment_id),
    CONSTRAINT fk_re_record    FOREIGN KEY (record_id)    REFERENCES record(id),
    CONSTRAINT fk_re_equipment FOREIGN KEY (equipment_id) REFERENCES equipment(id)
);

-- --------------------------------------- полигоны муниципалитетов (запрос №9)
-- Синтетические полигоны: диаграмма Вороного по 26 НП, обрезанная по bounds
CREATE TABLE IF NOT EXISTS municipality (
    id      INTEGER PRIMARY KEY,
    name    VARCHAR NOT NULL UNIQUE,
    geom    GEOMETRY NOT NULL,
    lat_min DOUBLE NOT NULL,
    lat_max DOUBLE NOT NULL,
    lon_min DOUBLE NOT NULL,
    lon_max DOUBLE NOT NULL
);
