-- Q07. Плотность записей по сетке 0.5° × 0.5°. Вариант NOGEO.
-- Бизнес-вопрос: как распределены объекты по территории (тепловая карта по ячейкам)?
-- Ожидаемая размерность: до 10 строк (топ-10 ячеек), совпадает с geo-вариантом.
SELECT floor(lat / $step) AS cell_lat,
       floor(lon / $step) AS cell_lon,
       count(*) AS records_cnt
FROM record
GROUP BY cell_lat, cell_lon
ORDER BY records_cnt DESC
LIMIT $top_n;
