-- Pergunta: quais bairros da região tiveram a gasolina mais barata nos últimos 12 meses?
-- Média de cada posto no período, depois média dos postos do bairro.
-- Só entram bairros com pelo menos 3 postos pesquisados, para o resultado
-- não apontar um posto específico.
-- Os nomes de bairro foram padronizados no analise.py (JD -> JARDIM etc.).
WITH periodo AS (
    SELECT strftime('%Y-%m', MAX(data), 'start of month', '-11 months') AS inicio
    FROM coletas
),
posto AS (
    SELECT cidade, bairro, posto, AVG(preco) AS preco
    FROM coletas, periodo
    WHERE mes >= periodo.inicio
      AND produto = 'GASOLINA'
    GROUP BY cidade, bairro, posto
),
media_regiao AS (
    SELECT AVG(preco) AS media FROM posto
)
SELECT
    RANK() OVER (ORDER BY AVG(preco))                    AS posicao,
    bairro,
    cidade,
    COUNT(*)                                             AS postos,
    ROUND(AVG(preco), 3)                                 AS gasolina,
    ROUND(AVG(preco) - (SELECT media FROM media_regiao), 3) AS diferenca_media_regiao
FROM posto
GROUP BY cidade, bairro
HAVING COUNT(*) >= 3
ORDER BY gasolina;
