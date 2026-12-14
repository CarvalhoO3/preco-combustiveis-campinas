-- Pergunta a): o posto de bandeira branca cobra menos que o bandeirado?
-- Comparação justa: só compara postos do MESMO bairro, na MESMA semana, com o MESMO produto.
-- Assim a diferença não mistura semanas de preço alto com semanas de preço baixo,
-- nem bairros caros com bairros baratos.
-- Grão da saída: uma linha por bairro + semana + produto que tem os dois tipos de posto.
-- Lê: int_preco_posto_semana (preço médio de cada posto na semana, saído do dbt).
with posto_semana as (
    select semana_inicio, ano_iso, bairro, produto, tipo_bandeira, cnpj, preco_medio
    from main.int_preco_posto_semana
    where produto in ('GASOLINA_COMUM', 'ETANOL')
      and bairro <> 'NAO INFORMADO'
),

-- Média de cada tipo dentro do bairro e da semana (cada posto pesa igual).
por_tipo as (
    select
        semana_inicio,
        any_value(ano_iso)   as ano_iso,
        bairro,
        produto,
        tipo_bandeira,
        count(*)             as qtd_postos,
        avg(preco_medio)     as preco
    from posto_semana
    group by semana_inicio, bairro, produto, tipo_bandeira
)

-- Junta branca e bandeirada lado a lado; o inner join descarta bairro-semana com um tipo só.
select
    b.semana_inicio,
    b.ano_iso,
    b.bairro,
    b.produto,
    b.qtd_postos                      as postos_branca,
    d.qtd_postos                      as postos_bandeirada,
    b.preco                           as preco_branca,
    d.preco                           as preco_bandeirada,
    b.preco - d.preco                 as diferenca      -- negativo = branca mais barata
from por_tipo b
join por_tipo d
  on  d.semana_inicio = b.semana_inicio
  and d.bairro        = b.bairro
  and d.produto       = b.produto
  and d.tipo_bandeira = 'BANDEIRADA'
where b.tipo_bandeira = 'BRANCA'
order by b.produto, b.semana_inicio, b.bairro
