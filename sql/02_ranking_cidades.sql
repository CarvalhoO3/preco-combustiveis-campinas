-- Pergunta: em qual cidade o litro foi mais barato nos últimos 12 meses?
-- Média de cada posto no período, depois média dos postos da cidade.
-- Os últimos 12 meses contam a partir do mês mais recente da base.
WITH periodo AS (
    SELECT strftime('%Y-%m', MAX(data), 'start of month', '-11 months') AS inicio
    FROM coletas
),
posto AS (
    SELECT cidade, produto, posto, AVG(preco) AS preco
    FROM coletas, periodo
    WHERE mes >= periodo.inicio
    GROUP BY cidade, produto, posto
),
cidade AS (
    SELECT
        cidade,
        AVG(CASE WHEN produto = 'GASOLINA' THEN preco END)            AS gasolina,
        AVG(CASE WHEN produto = 'ETANOL'   THEN preco END)            AS etanol,
        COUNT(DISTINCT CASE WHEN produto = 'GASOLINA' THEN posto END) AS postos
    FROM posto
    GROUP BY cidade
)
SELECT
    RANK() OVER (ORDER BY gasolina)      AS posicao_gasolina,
    RANK() OVER (ORDER BY etanol)        AS posicao_etanol,
    cidade,
    postos,
    ROUND(gasolina, 3)                   AS gasolina,
    ROUND(etanol, 3)                     AS etanol,
    ROUND(100.0 * etanol / gasolina, 1)  AS etanol_pct_gasolina
FROM cidade
ORDER BY gasolina;
