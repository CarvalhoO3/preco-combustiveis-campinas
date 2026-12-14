-- Teste singular de atualização: falha (devolve 1 linha) se a coleta mais recente
-- tiver mais de N dias (variável dias_max_sem_dado, padrão 45).
-- Olha SÓ a data máxima: buracos antigos (ex.: sem coleta de 24/08 a 26/10/2020) não importam.
select
    max(data_coleta)                       as ultima_coleta,
    current_date - max(data_coleta)        as dias_sem_dado
from {{ ref('stg_precos') }}
having max(data_coleta) is null
    or current_date - max(data_coleta) > {{ var('dias_max_sem_dado') }}
