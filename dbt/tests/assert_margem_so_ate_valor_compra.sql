-- O mart_margem não pode ter mês depois da última publicação do Valor de Compra.
select *
from {{ ref('mart_margem') }}
where mes > date_trunc('month', date '{{ var("data_fim_valor_compra") }}')
