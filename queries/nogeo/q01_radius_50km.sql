-- Q01. Записи в радиусе 50 км от точки (Сыктывкар). Вариант NOGEO.
-- Бизнес-вопрос: какие объекты находятся в 50-километровой зоне вокруг Сыктывкара?
-- Ожидаемая размерность: ~10 000 строк (совпадает с geo-вариантом).
-- Аппроксимация: предфильтр по прямоугольнику, описанному вокруг круга (bbox),
-- затем точная проверка по формуле гаверсинусов (радиус Земли 6 371 000 м —
-- то же значение, что использует ST_Distance_Sphere в DuckDB Spatial).
WITH pre AS (
    SELECT r.id, r.name, r.name_ru, r.type_id, r.place_id, r.lat, r.lon
    FROM record r
    WHERE r.lat BETWEEN $ymin AND $ymax
      AND r.lon BETWEEN $xmin AND $xmax
)
SELECT p.id, p.name, p.name_ru, p.place_id,
       6371000.0 * 2 * asin(sqrt(
           power(sin(radians(p.lat - $lat) / 2), 2) +
           cos(radians($lat)) * cos(radians(p.lat)) *
           power(sin(radians(p.lon - $lon) / 2), 2))) AS dist_m
FROM pre p
WHERE 6371000.0 * 2 * asin(sqrt(
           power(sin(radians(p.lat - $lat) / 2), 2) +
           cos(radians($lat)) * cos(radians(p.lat)) *
           power(sin(radians(p.lon - $lon) / 2), 2))) <= $radius_m
ORDER BY dist_m;
