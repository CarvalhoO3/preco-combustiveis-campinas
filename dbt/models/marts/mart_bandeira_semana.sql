-- Pergunta: posto de bandeira branca é mais barato que o bandeirado?
-- Grão: uma linha por semana + produto + tipo de bandeira.
select
    semana_inicio,
    any_value(ano_iso)                               as ano_iso,
    any_value(semana_iso)                            as semana_iso,
    produto,
    tipo_bandeira,
    count(distinct cnpj)                             as qtd_postos,
    round(avg(preco_medio), 3)::decimal(10, 3)       as preco_medio,
    round(median(preco_medio), 3)::decimal(10, 3)    as preco_mediano,
    min(preco_medio)                                 as preco_minimo,
    max(preco_medio)                                 as preco_maximo
from {{ ref('int_preco_posto_semana') }}
where produto in ('{{ var("produtos_marts") | join("', '") }}')
group by semana_inicio, produto, tipo_bandeira
