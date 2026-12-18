-- Q06. Ближайший населённый пункт для каждой записи. Вариант GEO.
-- Бизнес-вопрос: к какому НП привязана каждая запись и на каком расстоянии?
-- Ожидаемая размерность: 50 000 строк (по одной на запись).
SELECT r.id AS record_id, np.id AS place_id, np.name AS place_name,
       ST_Distance_Sphere(r.geom, np.geom) AS dist_m
FROM record r
CROSS JOIN LATERAL (
    SELECT p.id, p.name, p.geom
    FROM place p
    ORDER BY ST_Distance(p.geom, r.geom)
    LIMIT 1
) np;
