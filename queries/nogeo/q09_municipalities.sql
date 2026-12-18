-- Q09. Join с муниципалитетами через bbox (аппроксимация полигонов). Вариант NOGEO.
-- Бизнес-вопрос: сколько записей находится в каждом муниципалитете?
-- Ожидаемая размерность: 26 строк, но значения ОТЛИЧАЮТСЯ от geo-варианта:
-- bbox-прямоугольники диагональной диаграммы Вороного перекрываются, поэтому
-- одна точка может попасть сразу в несколько bbox (сумма > 50 000). Это ограничение
-- аппроксимации описано в отчёте (раздел «Выводы»).
SELECT m.name AS municipality, count(*) AS records_cnt
FROM record r
JOIN municipality m
  ON r.lat BETWEEN m.lat_min AND m.lat_max
 AND r.lon BETWEEN m.lon_min AND m.lon_max
GROUP BY m.name
ORDER BY records_cnt DESC;
