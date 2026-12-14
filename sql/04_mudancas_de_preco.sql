-- Em que semana cada posto mudou o preço, e de quanto?
-- CTE + função de janela LAG: compara cada visita da ANP ao posto com a visita anterior
-- ao MESMO posto e produto. Como a ANP não visita todo posto toda semana, a coluna
-- semanas_desde_anterior diz quanto tempo passou entre as duas visitas.
-- Grão da saída: uma linha por visita que tem visita anterior (gasolina comum e etanol).
with visitas as (
    select cnpj, produto, semana_inicio, preco_medio::double as preco
    from main.int_preco_posto_semana
    where produto in ('GASOLINA_COMUM', 'ETANOL')
),

com_anterior as (
    select
        cnpj,
        produto,
        semana_inicio,
        preco,
        lag(preco)         over janela as preco_anterior,
        lag(semana_inicio) over janela as semana_anterior
    from visitas
    window janela as (partition by cnpj, produto order by semana_inicio)
)

select
    cnpj,
    produto,
    semana_anterior,
    semana_inicio,
    date_diff('week', semana_anterior, semana_inicio)     as semanas_desde_anterior,
    preco_anterior,
    preco,
    round(preco - preco_anterior, 3)                      as variacao,
    round(preco - preco_anterior, 3) <> 0                 as mudou
from com_anterior
where preco_anterior is not null
order by produto, cnpj, semana_inicio
