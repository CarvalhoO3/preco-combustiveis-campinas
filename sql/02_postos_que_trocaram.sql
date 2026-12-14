-- Pergunta a), teste mais forte: quais postos trocaram entre bandeira branca e bandeirada, e quando.
-- Usa LAG para comparar o tipo de bandeira de cada posto com o da visita anterior dele.
-- Grão da saída: uma linha por troca (posto + semana em que a troca apareceu na coleta).
-- O CNPJ fica só aqui dentro; nenhum arquivo de resultados mostra posto.
with visitas as (
    -- Uma linha por posto e semana (qualquer produto): o tipo de bandeira daquela semana.
    select cnpj, semana_inicio, any_value(tipo_bandeira) as tipo_bandeira
    from main.int_preco_posto_semana
    group by cnpj, semana_inicio
),

com_anterior as (
    select
        cnpj,
        semana_inicio,
        tipo_bandeira,
        lag(tipo_bandeira) over (partition by cnpj order by semana_inicio) as tipo_anterior,
        lag(semana_inicio) over (partition by cnpj order by semana_inicio) as semana_anterior
    from visitas
)

select
    cnpj,
    semana_anterior        as ultima_semana_antes,
    semana_inicio          as primeira_semana_depois,
    tipo_anterior          as de_tipo,
    tipo_bandeira          as para_tipo
from com_anterior
where tipo_anterior is not null
  and tipo_anterior <> tipo_bandeira
order by cnpj, semana_inicio
