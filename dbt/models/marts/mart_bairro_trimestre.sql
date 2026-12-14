-- Pergunta: quais bairros de Campinas são mais caros?
-- Grão: uma linha por trimestre + bairro + produto.
-- Cada posto pesa igual: média do posto no trimestre primeiro, depois média do bairro.
-- Só entram bairros com pelo menos 2 postos no trimestre (variável min_postos_bairro):
-- com 1 posto, o "preço do bairro" seria o preço de um único posto.
with posto_trimestre as (
    select
        trimestre,
        bairro,
        produto,
        cnpj,
        avg(preco_venda) as preco_posto
    from {{ ref('stg_precos') }}
    where produto in ('{{ var("produtos_marts") | join("', '") }}')
      and bairro <> 'NAO INFORMADO'
    group by trimestre, bairro, produto, cnpj
),

cidade as (
    select trimestre, produto, avg(preco_posto) as preco_medio_cidade
    from posto_trimestre
    group by trimestre, produto
),

bairro as (
    select
        trimestre,
        bairro,
        produto,
        count(*)                                        as qtd_postos,
        round(avg(preco_posto), 3)::decimal(10, 3)      as preco_medio,
        round(median(preco_posto), 3)::decimal(10, 3)   as preco_mediano
    from posto_trimestre
    group by trimestre, bairro, produto
    having count(*) >= {{ var('min_postos_bairro') }}
)

select
    cast(b.trimestre as varchar) || '|' || b.bairro || '|' || b.produto as id_trimestre_bairro_produto,
    b.trimestre,
    year(b.trimestre) || '-T' || quarter(b.trimestre)                    as trimestre_rotulo,
    b.bairro,
    b.produto,
    b.qtd_postos,
    b.preco_medio,
    b.preco_mediano,
    round(c.preco_medio_cidade, 3)::decimal(10, 3)                       as preco_medio_cidade,
    round(100 * (b.preco_medio / c.preco_medio_cidade - 1), 2)           as diferenca_cidade_pct
from bairro b
join cidade c using (trimestre, produto)
