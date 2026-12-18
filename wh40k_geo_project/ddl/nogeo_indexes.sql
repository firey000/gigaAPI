-- ============================================================================
-- Индексы для варианта DATASET_NOGEO (DuckDB 2.0.1)
-- B-tree (ART) по lat, lon, составной (lat, lon), FK и полям фильтрации.
-- ============================================================================

-- координатные B-tree индексы
CREATE INDEX IF NOT EXISTS idx_record_lat   ON record (lat);
CREATE INDEX IF NOT EXISTS idx_record_lon   ON record (lon);
CREATE INDEX IF NOT EXISTS idx_record_latlon ON record (lat, lon);
CREATE INDEX IF NOT EXISTS idx_place_latlon ON place (lat, lon);

-- индексы по внешним ключам и полям фильтрации
CREATE INDEX IF NOT EXISTS idx_record_type    ON record (type_id);
CREATE INDEX IF NOT EXISTS idx_record_place   ON record (place_id);
CREATE INDEX IF NOT EXISTS idx_record_faction ON record (faction_id);
CREATE INDEX IF NOT EXISTS idx_record_race    ON record (race_id);
CREATE INDEX IF NOT EXISTS idx_record_rank    ON record (rank_id);
CREATE INDEX IF NOT EXISTS idx_record_danger  ON record (danger);
CREATE INDEX IF NOT EXISTS idx_rf_faction     ON record_faction (faction_id);
CREATE INDEX IF NOT EXISTS idx_re_equipment   ON record_equipment (equipment_id);
CREATE INDEX IF NOT EXISTS idx_faction_parent ON faction (parent_id);
CREATE INDEX IF NOT EXISTS idx_muni_bbox      ON municipality (lat_min, lat_max, lon_min, lon_max);
