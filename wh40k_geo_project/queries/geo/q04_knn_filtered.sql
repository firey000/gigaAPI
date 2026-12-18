-- Q04. KNN с фильтром по типу и фракции: 20 ближайших персонажей фракции «Империум». Вариант GEO.
-- Бизнес-вопрос: кто из имперских персонажей ближе всего к точке?
-- Ожидаемая размерность: 20 строк.
SELECT r.id, r.name, r.name_ru,
       ST_Distance_Sphere(r.geom, ST_Point($lon, $lat)) AS dist_m
FROM record r
JOIN record_faction rf ON rf.record_id = r.id
WHERE rf.faction_id = $faction_id
  AND r.type_id = $type_id
ORDER BY dist_m
LIMIT $k;
