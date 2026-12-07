-- Pergunta: em que meses, e em quais cidades, o etanol compensou?
-- Regra prática: o etanol rende cerca de 70% da gasolina, então compensa
-- quando custa até 70% do preço dela. A regra é aproximada e varia de carro para carro.
-- Médias por posto no mês, depois média da cidade no mês.
WITH posto_mes AS (
    SELECT cidade, mes, produto, posto, AVG(preco) AS preco
    FROM coletas
    GROUP BY cidade, mes, produto, posto
),
cidade_mes AS (
    SELECT
        cidade,
        mes,
        AVG(CASE WHEN produto = 'GASOLINA' THEN preco END) AS gasolina,
        AVG(CASE WHEN produto = 'ETANOL'   THEN preco END) AS etanol
    FROM posto_mes
    GROUP BY cidade, mes
)
SELECT
    cidade,
    mes,
    ROUND(gasolina, 3)                                      AS gasolina,
    ROUND(etanol, 3)                                        AS etanol,
    ROUND(100.0 * etanol / gasolina, 1)                     AS etanol_pct_gasolina,
    CASE WHEN etanol / gasolina <= 0.70 THEN 1 ELSE 0 END   AS etanol_compensou
FROM cidade_mes
WHERE gasolina IS NOT NULL AND etanol IS NOT NULL
ORDER BY cidade, mes;
