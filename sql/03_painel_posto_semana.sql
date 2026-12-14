-- Base da regressão com efeito fixo de posto e de semana (pergunta a).
-- Grão: uma linha por posto + semana + produto (gasolina comum e etanol).
-- A coluna "trocou" marca os postos que aparecem como branca em alguma semana e
-- como bandeirada em outra: só eles informam o efeito dentro do mesmo posto.
with base as (
    select cnpj, semana_inicio, ano_iso, produto, tipo_bandeira, preco_medio::double as preco
    from main.int_preco_posto_semana
    where produto in ('GASOLINA_COMUM', 'ETANOL')
)

select
    *,
    (tipo_bandeira = 'BRANCA')::int                                         as branca,
    count(distinct tipo_bandeira) over (partition by cnpj, produto) > 1     as trocou
from base
order by produto, cnpj, semana_inicio
