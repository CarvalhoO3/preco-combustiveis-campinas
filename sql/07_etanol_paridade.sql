-- Pergunta b): em quantas semanas o etanol custou 70% ou menos da gasolina comum.
-- Duas leituras da mesma semana:
--   razao_mart: média de todos os postos (mart_etanol_paridade, do dbt);
--   razao_pareada: só postos que tiveram os DOIS preços coletados naquela semana,
--                  para conferir se a troca de postos na amostra muda a resposta.
-- Grão da saída: uma linha por semana.
with pares as (
    select
        semana_inicio,
        avg(case when produto = 'ETANOL' then preco_medio end)          as etanol,
        avg(case when produto = 'GASOLINA_COMUM' then preco_medio end)  as gasolina
    from main.int_preco_posto_semana
    where produto in ('ETANOL', 'GASOLINA_COMUM')
    group by semana_inicio, cnpj
    having count(distinct produto) = 2
),

pareada as (
    select semana_inicio, avg(etanol) / avg(gasolina) as razao_pareada, count(*) as postos_pareados
    from pares
    group by semana_inicio
)

select
    m.semana_inicio,
    m.ano_iso,
    m.preco_etanol,
    m.preco_gasolina,
    m.qtd_postos_etanol,
    m.qtd_postos_gasolina,
    m.razao_etanol_gasolina   as razao_mart,
    m.etanol_compensa,
    p.razao_pareada,
    p.postos_pareados
from main.mart_etanol_paridade m
left join pareada p using (semana_inicio)
order by m.semana_inicio
