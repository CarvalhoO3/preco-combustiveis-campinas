-- Sinaliza coletas de diesel muito acima do normal.
-- Regra: preço mais de 25% acima da mediana do mesmo produto no mesmo mês (em Campinas).
-- Grão: uma linha por coleta de diesel (mesmo grão do stg_precos, só diesel).
-- Por causa desses casos (7,9% das coletas de 2023 em diante, ver diesel.desde_2023 em
-- resultados/numeros.json), diesel fica fora dos marts por enquanto.
with diesel as (
    select cnpj, revenda, bairro, bandeira, produto, data_coleta, mes, preco_venda, arquivo_origem
    from {{ ref('stg_precos') }}
    where produto like 'DIESEL%'
),

mediana as (
    select produto, mes, median(preco_venda) as mediana_mes
    from diesel
    group by produto, mes
)

select
    d.*,
    m.mediana_mes,
    round(d.preco_venda / m.mediana_mes - 1, 4)                         as acima_mediana_pct,
    d.preco_venda > m.mediana_mes * (1 + {{ var('limite_outlier_diesel') }}) as eh_outlier
from diesel d
join mediana m using (produto, mes)
