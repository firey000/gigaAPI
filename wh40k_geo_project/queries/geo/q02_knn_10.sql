-- Q02. KNN: 10 ближайших записей к точке (Сыктывкар). Вариант GEO.
-- Бизнес-вопрос: какие 10 объектов ближе всего к заданной точке?
-- Ожидаемая размерность: 10 строк.
-- В DuckDB Spatial KNN-оператор <-> для GEOMETRY отсутствует, поэтому выполняется
-- полное сканирование + Top-N сортировка по ST_Distance_Sphere (см. отчёт).
SELECT id, name, name_ru,
       ST_Distance_Sphere(geom, ST_Point($lon, $lat)) AS dist_m
FROM record
ORDER BY dist_m
LIMIT $k;
