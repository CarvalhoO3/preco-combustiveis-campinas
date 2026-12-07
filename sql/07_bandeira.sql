-- Pergunta: posto sem bandeira (bandeira branca) cobra menos que os de grandes distribuidoras?
-- Últimos 12 meses, média de cada posto e depois média do grupo.
-- Bandeiras com poucos postos na região ficam em "OUTRAS".
WITH periodo AS (
    SELECT strftime('%Y-%m', MAX(data), 'start of month', '-11 months') AS inicio
    FROM coletas
),
posto AS (
    SELECT
        CASE WHEN bandeira IN ('BRANCA', 'IPIRANGA', 'RAIZEN', 'VIBRA')
             THEN bandeira ELSE 'OUTRAS' END AS grupo,
        produto, posto, AVG(preco) AS preco
    FROM coletas, periodo
    WHERE mes >= periodo.inicio
    GROUP BY grupo, produto, posto
)
SELECT
    grupo,
    COUNT(DISTINCT CASE WHEN produto = 'GASOLINA' THEN posto END) AS postos,
    ROUND(AVG(CASE WHEN produto = 'GASOLINA' THEN preco END), 3)  AS gasolina,
    ROUND(AVG(CASE WHEN produto = 'ETANOL'   THEN preco END), 3)  AS etanol
FROM posto
GROUP BY grupo
ORDER BY gasolina;
