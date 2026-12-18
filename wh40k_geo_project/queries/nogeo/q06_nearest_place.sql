-- Q06. Ближайший населённый пункт для каждой записи. Вариант NOGEO.
-- Бизнес-вопрос: к какому НП привязана каждая запись и на каком расстоянии?
-- Ожидаемая размерность: 50 000 строк (по одной на запись), совпадает с geo-вариантом.
SELECT r.id AS record_id, np.id AS place_id, np.name AS place_name,
       6371000.0 * 2 * asin(sqrt(
           power(sin(radians(r.lat - np.lat) / 2), 2) +
           cos(radians(np.lat)) * cos(radians(r.lat)) *
           power(sin(radians(r.lon - np.lon) / 2), 2))) AS dist_m
FROM record r
CROSS JOIN LATERAL (
    SELECT p.id, p.name, p.lat, p.lon
    FROM place p
    ORDER BY 6371000.0 * 2 * asin(sqrt(
                 power(sin(radians(p.lat - r.lat) / 2), 2) +
                 cos(radians(r.lat)) * cos(radians(p.lat)) *
                 power(sin(radians(p.lon - r.lon) / 2), 2)))
    LIMIT 1
) np;
