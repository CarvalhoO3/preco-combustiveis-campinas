-- Grão: UMA linha por posto (CNPJ) + produto + semana ISO (semana_inicio).
-- Se a ANP coletou o mesmo posto/produto mais de uma vez na semana, vale a média das coletas.
-- Bandeira e bairro: o valor da coleta mais recente da semana (o posto pode trocar de bandeira).
select
    cnpj || '|' || produto || '|' || strftime(semana_inicio, '%Y-%m-%d') as id_posto_produto_semana,
    cnpj,
    produto,
    semana_inicio,
    any_value(ano_iso)                                   as ano_iso,
    any_value(semana_iso)                                as semana_iso,
    arg_max(revenda, data_coleta)                        as revenda,
    arg_max(bairro, data_coleta)                         as bairro,
    arg_max(bandeira, data_coleta)                       as bandeira,
    arg_max(tipo_bandeira, data_coleta)                  as tipo_bandeira,
    round(avg(preco_venda), 3)::decimal(10, 3)           as preco_medio,
    count(*)                                             as qtd_coletas,
    max(data_coleta)                                     as ultima_coleta
from {{ ref('stg_precos') }}
group by cnpj, produto, semana_inicio
