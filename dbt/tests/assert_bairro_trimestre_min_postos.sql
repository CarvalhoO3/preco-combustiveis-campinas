-- Nenhum bairro do mart pode ter menos postos que o mínimo (variável min_postos_bairro).
select *
from {{ ref('mart_bairro_trimestre') }}
where qtd_postos < {{ var('min_postos_bairro') }}
