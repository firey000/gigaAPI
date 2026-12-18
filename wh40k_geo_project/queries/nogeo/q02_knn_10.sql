-- Q02. KNN: 10 ближайших записей к точке (Сыктывкар). Вариант NOGEO.
-- Бизнес-вопрос: какие 10 объектов ближе всего к заданной точке?
-- Ожидаемая размерность: 10 строк.
-- Полное сканирование + сортировка по гаверсинусу: B-tree по (lat, lon) не может
-- ускорить ORDER BY по расстоянию — это ожидаемое поведение (см. отчёт).
SELECT id, name, name_ru,
       6371000.0 * 2 * asin(sqrt(
           power(sin(radians(lat - $lat) / 2), 2) +
           cos(radians($lat)) * cos(radians(lat)) *
           power(sin(radians(lon - $lon) / 2), 2))) AS dist_m
FROM record
ORDER BY dist_m
LIMIT $k;
