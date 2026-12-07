-- Pergunta: dentro da mesma cidade, quanto o posto mais caro cobra a mais que o mais barato?
-- Últimos 12 meses. Média de cada posto no período; só entram postos com
-- pelo menos 3 coletas do produto, para um preço isolado não decidir o resultado.
-- Os postos não são identificados: o resultado mostra só os preços.
-- economia_tanque_50l: diferença em reais para encher 50 litros.
WITH periodo AS (
    SELECT strftime('%Y-%m', MAX(data), 'start of month', '-11 months') AS inicio
    FROM coletas
),
posto AS (
    SELECT cidade, produto, posto, AVG(preco) AS preco
    FROM coletas, periodo
    WHERE mes >= periodo.inicio
    GROUP BY cidade, produto, posto
    HAVING COUNT(*) >= 3
)
SELECT
    cidade,
    produto,
    COUNT(*)                                     AS postos,
    ROUND(MIN(preco), 3)                         AS posto_mais_barato,
    ROUND(AVG(preco), 3)                         AS media_cidade,
    ROUND(MAX(preco), 3)                         AS posto_mais_caro,
    ROUND(MAX(preco) - MIN(preco), 3)            AS diferenca,
    ROUND(100.0 * (MAX(preco) / MIN(preco) - 1), 1) AS diferenca_pct,
    ROUND(50 * (MAX(preco) - MIN(preco)), 2)     AS economia_tanque_50l
FROM posto
GROUP BY cidade, produto
ORDER BY produto DESC, diferenca DESC;
