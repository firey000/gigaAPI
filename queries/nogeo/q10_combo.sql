-- Q10. Комбинированный запрос: радиус 50 км + фильтр по фракции/типу + сортировка по расстоянию + LIMIT 20. Вариант NOGEO.
-- Бизнес-вопрос: 20 ближайших имперских персонажей в радиусе 50 км от точки.
-- Ожидаемая размерность: 20 строк, совпадает с geo-вариантом.
SELECT r.id, r.name, r.name_ru,
       6371000.0 * 2 * asin(sqrt(
           power(sin(radians(r.lat - $lat) / 2), 2) +
           cos(radians($lat)) * cos(radians(r.lat)) *
           power(sin(radians(r.lon - $lon) / 2), 2))) AS dist_m
FROM record r
JOIN record_faction rf ON rf.record_id = r.id
WHERE rf.faction_id = $faction_id
  AND r.type_id = $type_id
  AND r.lat BETWEEN $ymin AND $ymax
  AND r.lon BETWEEN $xmin AND $xmax
  AND 6371000.0 * 2 * asin(sqrt(
           power(sin(radians(r.lat - $lat) / 2), 2) +
           cos(radians($lat)) * cos(radians(r.lat)) *
           power(sin(radians(r.lon - $lon) / 2), 2))) <= $radius_m
ORDER BY dist_m
LIMIT $limit_n;
