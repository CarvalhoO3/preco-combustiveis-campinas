-- AVISO (não quebra o pipeline): lista as coletas de diesel marcadas como fora da curva.
-- Serve para acompanhar o problema; o diesel já está fora dos marts.
{{ config(severity = 'warn') }}
select cnpj, produto, data_coleta, preco_venda, mediana_mes, acima_mediana_pct
from {{ ref('int_diesel_outliers') }}
where eh_outlier
