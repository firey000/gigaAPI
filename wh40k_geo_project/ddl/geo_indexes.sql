-- ============================================================================
-- Индексы для варианта DATASET_GEO (DuckDB 2.0.1 + spatial)
-- R-tree (RTREE) для пространственных столбцов + ART-индексы для FK/фильтров.
-- ============================================================================
LOAD spatial;
SET geometry_always_xy = true;

-- пространственные R-tree индексы (используются для ST_DWithin / ST_Intersects)
CREATE INDEX IF NOT EXISTS idx_record_geom   ON record USING RTREE (geom);
CREATE INDEX IF NOT EXISTS idx_place_geom    ON place  USING RTREE (geom);
CREATE INDEX IF NOT EXISTS idx_muni_geom     ON municipality USING RTREE (geom);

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
-- координатные столбцы тоже индексированы: в geo-варианте lat/lon — денормализованная
-- копия geom, и часть запросов (сетка, bbox-префильтр) может идти по ним;
-- основной путь — R-tree по geom.
CREATE INDEX IF NOT EXISTS idx_record_latlon  ON record (lat, lon);
