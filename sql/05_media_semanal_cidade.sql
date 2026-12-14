-- Pergunta d): semanas em que a média da cidade subiu 2% ou mais.
-- CTE + LAG sobre a série semanal da média da cidade (média dos postos, cada posto pesa igual).
-- Só conta como alta quando a semana anterior existe de fato (7 dias antes): o buraco de
-- coleta de ago a out/2020 não vira "alta" falsa.
-- Grão da saída: uma linha por semana e produto.
with media as (
    select produto, semana_inicio, avg(preco_medio::double) as media_cidade, count(*) as qtd_postos
    from main.int_preco_posto_semana
    where produto in ('GASOLINA_COMUM', 'ETANOL')
    group by produto, semana_inicio
),

com_anterior as (
    select
        *,
        lag(media_cidade)  over (partition by produto order by semana_inicio) as media_anterior,
        lag(semana_inicio) over (partition by produto order by semana_inicio) as semana_anterior
    from media
)

select
    produto,
    semana_inicio,
    qtd_postos,
    media_cidade,
    media_anterior,
    media_cidade / media_anterior - 1                                      as variacao_pct,
    semana_anterior = semana_inicio - interval 7 day                       as anterior_e_consecutiva
from com_anterior
order by produto, semana_inicio
