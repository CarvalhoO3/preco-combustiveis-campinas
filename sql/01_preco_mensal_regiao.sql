-- Pergunta: quanto custou o litro da gasolina comum e do etanol na região, mês a mês?
-- Grão da tabela coletas: uma linha por posto, produto e dia de coleta.
-- Um posto pode ser visitado várias vezes no mês. Para ele não pesar mais que
-- os outros, tiro primeiro a média de cada posto no mês e depois a média entre postos.
-- etanol_pct_gasolina: preço do etanol como % do preço da gasolina
-- (até 70% costuma compensar abastecer com etanol).
WITH posto_mes AS (
    SELECT mes, produto, posto, AVG(preco) AS preco
    FROM coletas
    GROUP BY mes, produto, posto
),
regiao AS (
    SELECT
        mes,
        AVG(CASE WHEN produto = 'GASOLINA' THEN preco END)            AS gasolina,
        AVG(CASE WHEN produto = 'ETANOL'   THEN preco END)            AS etanol,
        COUNT(DISTINCT CASE WHEN produto = 'GASOLINA' THEN posto END) AS postos_gasolina,
        COUNT(DISTINCT CASE WHEN produto = 'ETANOL'   THEN posto END) AS postos_etanol
    FROM posto_mes
    GROUP BY mes
)
SELECT
    mes,
    ROUND(gasolina, 3)                AS gasolina,
    ROUND(etanol, 3)                  AS etanol,
    ROUND(100.0 * etanol / gasolina, 1) AS etanol_pct_gasolina,
    postos_gasolina,
    postos_etanol
FROM regiao
ORDER BY mes;
