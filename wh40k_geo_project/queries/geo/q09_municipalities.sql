-- Q09. Пространственный join с полигонами муниципалитетов. Вариант GEO.
-- Бизнес-вопрос: сколько записей находится в каждом муниципалитете?
-- Ожидаемая размерность: 26 строк (по муниципалитетам).
-- ST_Contains(m.geom, r.geom) — точка лежит внутри полигона (диаграмма Вороного по 26 НП).
SELECT m.name AS municipality, count(*) AS records_cnt
FROM record r
JOIN municipality m ON ST_Contains(m.geom, r.geom)
GROUP BY m.name
ORDER BY records_cnt DESC;
