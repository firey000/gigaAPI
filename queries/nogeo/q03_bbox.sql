-- Q03. Bounding box / viewport: записи в прямоугольнике карты. Вариант NOGEO.
-- Бизнес-вопрос: какие объекты попадают в видимую область карты (bbox)?
-- Ожидаемая размерность: ~8 000 строк (совпадает с geo-вариантом).
-- Комбинированный B-tree индекс (lat, lon): диапазон по lat + остаточный фильтр по lon.
SELECT r.id, r.name, r.name_ru, r.lat, r.lon
FROM record r
WHERE r.lat BETWEEN $ymin AND $ymax
  AND r.lon BETWEEN $xmin AND $xmax;
