-- Q08. Top-N населённых пунктов по числу записей. Вариант NOGEO.
-- Бизнес-вопрос: в каких НП сосредоточено больше всего объектов?
-- Ожидаемая размерность: 10 строк, совпадает с geo-вариантом.
SELECT p.name AS place_name, count(*) AS records_cnt
FROM record r
JOIN place p ON p.id = r.place_id
GROUP BY p.name
ORDER BY records_cnt DESC
LIMIT $top_n;
