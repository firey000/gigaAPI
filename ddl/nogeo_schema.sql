-- ============================================================================
-- Warhammer 40,000 / Республика Коми — схема БД (3НФ), вариант DATASET_NOGEO
-- СУБД: DuckDB 2.0.1 (без пространственного расширения; координаты — DOUBLE)
-- ============================================================================
-- Логические данные и справочники идентичны варианту dataset_geo; отличие —
-- координаты хранятся только как числовые пары (lat, lon) без GEOMETRY/R-tree.
-- ============================================================================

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
    CONSTRAINT chk_place_lat CHECK (lat BETWEEN 59.5835 AND 67.5222),
    CONSTRAINT chk_place_lon CHECK (lon BETWEEN 47.94 AND 64.0477)
);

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

CREATE TABLE IF NOT EXISTS image (
    id         INTEGER PRIMARY KEY,
    filename   VARCHAR NOT NULL UNIQUE,
    source_url VARCHAR NOT NULL
);

-- ------------------------------------------------------------- основная таблица
CREATE TABLE IF NOT EXISTS record (
    id               VARCHAR PRIMARY KEY,
    source_id        VARCHAR,                       -- exact ID from source XML (not unique in source)
    type_id          INTEGER NOT NULL,
    place_id         INTEGER NOT NULL,
    faction_id       INTEGER,
    race_id          INTEGER,
    rank_id          INTEGER,
    image_id         INTEGER,
    name             VARCHAR NOT NULL,
    name_ru          VARCHAR NOT NULL,
    description      VARCHAR NOT NULL,
    danger           VARCHAR,
    first_appearance DATE,
    lat              DOUBLE NOT NULL,
    lon              DOUBLE NOT NULL,
    CONSTRAINT fk_record_type    FOREIGN KEY (type_id)    REFERENCES record_type(id),
    CONSTRAINT fk_record_place   FOREIGN KEY (place_id)   REFERENCES place(id),
    CONSTRAINT fk_record_faction FOREIGN KEY (faction_id) REFERENCES faction(id),
    CONSTRAINT fk_record_race    FOREIGN KEY (race_id)    REFERENCES race(id),
    CONSTRAINT fk_record_rank    FOREIGN KEY (rank_id)    REFERENCES rank(id),
    CONSTRAINT fk_record_image   FOREIGN KEY (image_id)   REFERENCES image(id),
    CONSTRAINT chk_record_lat CHECK (lat BETWEEN 59.5835 AND 67.5222),
    CONSTRAINT chk_record_lon CHECK (lon BETWEEN 47.94 AND 64.0477),
    CONSTRAINT chk_danger CHECK (danger IN ('низкая', 'средняя', 'высокая', 'экстремальная'))
);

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

-- --------------------------------------- bbox муниципалитетов (аппроксимация полигонов)
-- В nogeo-варианте полигоны не хранятся: муниципалитет представлен только
-- прямоугольником (bbox), а принадлежность точки проверяется сравнением lat/lon.
CREATE TABLE IF NOT EXISTS municipality (
    id      INTEGER PRIMARY KEY,
    name    VARCHAR NOT NULL UNIQUE,
    lat_min DOUBLE NOT NULL,
    lat_max DOUBLE NOT NULL,
    lon_min DOUBLE NOT NULL,
    lon_max DOUBLE NOT NULL
);
