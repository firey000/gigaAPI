-- Q03. Bounding box / viewport: записи в прямоугольнике карты. Вариант GEO.
-- Бизнес-вопрос: какие объекты попадают в видимую область карты (bbox)?
-- Ожидаемая размерность: ~8 000 строк.
-- R-tree по record.geom (ST_Intersects с ST_MakeEnvelope).
SELECT r.id, r.name, r.name_ru, r.lat, r.lon
FROM record r
WHERE ST_Intersects(r.geom, ST_MakeEnvelope($xmin, $ymin, $xmax, $ymax));
