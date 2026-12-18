-- Q04. KNN с фильтром по типу и фракции: 20 ближайших персонажей фракции «Империум». Вариант NOGEO.
-- Бизнес-вопрос: кто из имперских персонажей ближе всего к точке?
-- Ожидаемая размерность: 20 строк.
SELECT r.id, r.name, r.name_ru,
       6371000.0 * 2 * asin(sqrt(
           power(sin(radians(r.lat - $lat) / 2), 2) +
           cos(radians($lat)) * cos(radians(r.lat)) *
           power(sin(radians(r.lon - $lon) / 2), 2))) AS dist_m
FROM record r
JOIN record_faction rf ON rf.record_id = r.id
WHERE rf.faction_id = $faction_id
  AND r.type_id = $type_id
ORDER BY dist_m
LIMIT $k;
