-- Pergunta e): margem bruta (preço de venda menos preço de compra) até ago/2020,
-- último mês em que a ANP publicou o preço de compra.
-- Mesmo cálculo do mart_margem, mas sem a média final: fica uma linha por posto e mês,
-- para medir a mediana e a faixa entre postos (o mart guarda só a média do grupo).
-- Grão da saída: uma linha por mês + produto + posto.
select
    mes,
    produto,
    any_value(tipo_bandeira)                  as tipo_bandeira,
    any_value(bandeira)                       as bandeira,
    cnpj,
    avg(preco_venda::double)                  as venda,
    avg(preco_compra::double)                 as compra,
    avg((preco_venda - preco_compra)::double) as margem
from main.stg_precos
where data_coleta <= date '2020-08-17'
  and preco_compra is not null
  and produto in ('GASOLINA_COMUM', 'ETANOL')
group by mes, produto, cnpj
order by produto, mes, cnpj
