-- Q10. Комбинированный запрос: радиус 50 км + фильтр по фракции/типу + сортировка по расстоянию + LIMIT 20. Вариант GEO.
-- Бизнес-вопрос: 20 ближайших имперских персонажей в радиусе 50 км от точки.
-- Ожидаемая размерность: 20 строк.
SELECT r.id, r.name, r.name_ru,
       ST_Distance_Sphere(r.geom, ST_Point($lon, $lat)) AS dist_m
FROM record r
JOIN record_faction rf ON rf.record_id = r.id
WHERE rf.faction_id = $faction_id
  AND r.type_id = $type_id
  AND ST_Intersects(r.geom, ST_MakeEnvelope($xmin, $ymin, $xmax, $ymax))
  AND ST_Distance_Sphere(r.geom, ST_Point($lon, $lat)) <= $radius_m
ORDER BY dist_m
LIMIT $limit_n;
