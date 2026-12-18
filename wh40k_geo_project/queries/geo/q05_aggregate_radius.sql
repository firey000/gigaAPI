-- Q05. Агрегация в радиусе: число записей по фракциям в радиусе 50 км. Вариант GEO.
-- Бизнес-вопрос: какие фракции представлены в 50-километровой зоне и сколько объектов у каждой?
-- Ожидаемая размерность: до 20 строк (по фракциям).
WITH pre AS MATERIALIZED (
    SELECT r.id, r.geom
    FROM record r
    WHERE ST_DWithin(r.geom, ST_Point($lon, $lat), $radius_deg)
)
SELECT f.name AS faction_name, count(*) AS records_cnt
FROM pre p
JOIN record_faction rf ON rf.record_id = p.id
JOIN faction f ON f.id = rf.faction_id
WHERE ST_Distance_Sphere(p.geom, ST_Point($lon, $lat)) <= $radius_m
GROUP BY f.name
ORDER BY records_cnt DESC;
