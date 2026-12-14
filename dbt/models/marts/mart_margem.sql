-- Pergunta: quanto o posto ganhava por litro (preço de venda menos preço de compra)?
-- A ANP só publicou o Valor de Compra até 17/08/2020, então este mart fica RESTRITO
-- a esse período (variável data_fim_valor_compra). Não é série atual.
-- Grão: uma linha por mês + produto + tipo de bandeira.
with posto_mes as (
    select
        mes,
        produto,
        tipo_bandeira,
        cnpj,
        avg(preco_venda)  as venda_posto,
        avg(preco_compra) as compra_posto
    from {{ ref('stg_precos') }}
    where data_coleta <= date '{{ var("data_fim_valor_compra") }}'
      and preco_compra is not null
      and produto in ('{{ var("produtos_marts") | join("', '") }}')
    group by mes, produto, tipo_bandeira, cnpj
)

select
    cast(mes as varchar) || '|' || produto || '|' || tipo_bandeira       as id_mes_produto_bandeira,
    mes,
    produto,
    tipo_bandeira,
    count(*)                                                              as qtd_postos,
    round(avg(venda_posto), 3)::decimal(10, 3)                            as preco_venda_medio,
    round(avg(compra_posto), 3)::decimal(10, 3)                           as preco_compra_medio,
    round(avg(venda_posto - compra_posto), 3)::decimal(10, 3)             as margem_media,
    round(100 * avg(venda_posto / compra_posto - 1), 2)                   as margem_media_pct
from posto_mes
group by mes, produto, tipo_bandeira
