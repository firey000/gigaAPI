-- Q05. Агрегация в радиусе: число записей по фракциям в радиусе 50 км. Вариант NOGEO.
-- Бизнес-вопрос: какие фракции представлены в 50-километровой зоне и сколько объектов у каждой?
-- Ожидаемая размерность: до 20 строк (по фракциям), совпадает с geo-вариантом.
WITH pre AS (
    SELECT r.id, r.lat, r.lon
    FROM record r
    WHERE r.lat BETWEEN $ymin AND $ymax
      AND r.lon BETWEEN $xmin AND $xmax
)
SELECT f.name AS faction_name, count(*) AS records_cnt
FROM pre p
JOIN record_faction rf ON rf.record_id = p.id
JOIN faction f ON f.id = rf.faction_id
WHERE 6371000.0 * 2 * asin(sqrt(
           power(sin(radians(p.lat - $lat) / 2), 2) +
           cos(radians($lat)) * cos(radians(p.lat)) *
           power(sin(radians(p.lon - $lon) / 2), 2))) <= $radius_m
GROUP BY f.name
ORDER BY records_cnt DESC;
