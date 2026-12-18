-- Q01. Записи в радиусе 50 км от точки (Сыктывкар). Вариант GEO.
-- Бизнес-вопрос: какие объекты находятся в 50-километровой зоне вокруг Сыктывкара?
-- Ожидаемая размерность: ~10 000 строк (записи в радиусе).
-- Пространственный префильтр: R-tree по record.geom (ST_DWithin), затем точная
-- проверка сферического расстояния ST_Distance_Sphere (метры) — так как ST_DWithin
-- в DuckDB Spatial считает евклидово расстояние в градусах.
WITH pre AS MATERIALIZED (
    SELECT r.id, r.name, r.name_ru, r.type_id, r.place_id, r.geom
    FROM record r
    WHERE ST_DWithin(r.geom, ST_Point($lon, $lat), $radius_deg)
)
SELECT p.id, p.name, p.name_ru, p.place_id,
       ST_Distance_Sphere(p.geom, ST_Point($lon, $lat)) AS dist_m
FROM pre p
WHERE ST_Distance_Sphere(p.geom, ST_Point($lon, $lat)) <= $radius_m
ORDER BY dist_m;
