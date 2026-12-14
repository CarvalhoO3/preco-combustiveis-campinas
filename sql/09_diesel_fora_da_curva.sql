-- Por que o diesel ficou fora da análise: quantas coletas de diesel o dbt marcou como
-- fora da curva (mais de 25% acima da mediana do mesmo produto no mesmo mês).
-- Grão da saída: uma linha por período (todo o período e de 2023 em diante).
select
    periodo,
    count(*) filter (where eh_outlier)  as coletas_fora_da_curva,
    count(*)                            as coletas_diesel
from (
    select eh_outlier, 'todo_periodo' as periodo from main.int_diesel_outliers
    union all
    select eh_outlier, 'desde_2023' as periodo from main.int_diesel_outliers
    where data_coleta >= date '2023-01-01'
)
group by periodo
order by periodo
