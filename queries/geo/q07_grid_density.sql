-- Q07. Плотность записей по сетке 0.5° × 0.5°. Вариант GEO.
-- Бизнес-вопрос: как распределены объекты по территории (тепловая карта по ячейкам)?
-- Ожидаемая размерность: до 10 строк (топ-10 ячеек).
SELECT floor(ST_Y(geom) / $step) AS cell_lat,
       floor(ST_X(geom) / $step) AS cell_lon,
       count(*) AS records_cnt
FROM record
GROUP BY cell_lat, cell_lon
ORDER BY records_cnt DESC
LIMIT $top_n;
