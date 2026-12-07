-- Pergunta: quanto o preço mudou do primeiro para o último mês da base, em cada cidade?
-- Média de cada posto no mês, depois média da cidade.
WITH limites AS (
    SELECT MIN(mes) AS primeiro, MAX(mes) AS ultimo FROM coletas
),
posto_mes AS (
    SELECT cidade, produto, mes, posto, AVG(preco) AS preco
    FROM coletas, limites
    WHERE mes IN (limites.primeiro, limites.ultimo)
    GROUP BY cidade, produto, mes, posto
),
cidade_mes AS (
    SELECT cidade, produto, mes, AVG(preco) AS preco
    FROM posto_mes
    GROUP BY cidade, produto, mes
)
SELECT
    c.cidade,
    c.produto,
    l.primeiro                                   AS mes_inicial,
    ROUND(i.preco, 3)                            AS preco_inicial,
    l.ultimo                                     AS mes_final,
    ROUND(f.preco, 3)                            AS preco_final,
    ROUND(100.0 * (f.preco / i.preco - 1), 1)    AS variacao_pct
FROM (SELECT DISTINCT cidade, produto FROM cidade_mes) c
CROSS JOIN limites l
JOIN cidade_mes i ON i.cidade = c.cidade AND i.produto = c.produto AND i.mes = l.primeiro
JOIN cidade_mes f ON f.cidade = c.cidade AND f.produto = c.produto AND f.mes = l.ultimo
ORDER BY c.produto DESC, variacao_pct;
