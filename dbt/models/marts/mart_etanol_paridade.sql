-- Pergunta: em quantas semanas abastecer com etanol valeu a pena?
-- Regra de bolso: etanol compensa quando custa até 70% da gasolina comum
-- (rende cerca de 70% do que a gasolina rende por litro).
-- Grão: uma linha por semana (só semanas com preço dos dois produtos).
with por_semana as (
    select
        semana_inicio,
        any_value(ano_iso)                                                as ano_iso,
        any_value(semana_iso)                                             as semana_iso,
        avg(case when produto = 'ETANOL' then preco_medio end)            as preco_etanol,
        avg(case when produto = 'GASOLINA_COMUM' then preco_medio end)    as preco_gasolina,
        count(distinct case when produto = 'ETANOL' then cnpj end)        as qtd_postos_etanol,
        count(distinct case when produto = 'GASOLINA_COMUM' then cnpj end) as qtd_postos_gasolina
    from {{ ref('int_preco_posto_semana') }}
    where produto in ('ETANOL', 'GASOLINA_COMUM')
    group by semana_inicio
)

select
    semana_inicio,
    ano_iso,
    semana_iso,
    round(preco_etanol, 3)::decimal(10, 3)                  as preco_etanol,
    round(preco_gasolina, 3)::decimal(10, 3)                as preco_gasolina,
    qtd_postos_etanol,
    qtd_postos_gasolina,
    round(preco_etanol / preco_gasolina, 4)                 as razao_etanol_gasolina,
    preco_etanol / preco_gasolina <= {{ var('limite_paridade') }} as etanol_compensa
from por_semana
where preco_etanol is not null
  and preco_gasolina is not null
