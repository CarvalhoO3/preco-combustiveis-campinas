-- Pergunta c): bairros mais caros, só onde a coleta é regular.
-- Bairro regular: 2 postos ou mais (já exigido no mart_bairro_trimestre) em pelo menos
-- metade dos trimestres da série, contado no mart da gasolina comum.
-- Grão da saída: uma linha por posto + trimestre + produto, com a mediana da cidade no trimestre.
with trimestres as (
    select count(distinct trimestre) as total
    from main.mart_bairro_trimestre
),

regulares as (
    select bairro
    from main.mart_bairro_trimestre
    where produto = 'GASOLINA_COMUM'
    group by bairro
    having count(*) >= (select total from trimestres) / 2.0
),

-- Média de cada posto no trimestre, com o mesmo trimestre (da data da coleta) usado no mart.
posto_trimestre as (
    select trimestre, produto, bairro, cnpj, avg(preco_venda::double) as preco_posto
    from main.stg_precos
    where produto in ('GASOLINA_COMUM', 'ETANOL')
      and bairro <> 'NAO INFORMADO'
    group by trimestre, produto, bairro, cnpj
),

cidade as (
    select trimestre, produto, median(preco_posto) as mediana_cidade, count(*) as postos_cidade
    from posto_trimestre
    group by trimestre, produto
)

select p.*, c.mediana_cidade, c.postos_cidade, p.bairro in (select bairro from regulares) as bairro_regular
from posto_trimestre p
join cidade c using (trimestre, produto)
order by p.produto, p.trimestre, p.bairro, p.cnpj
