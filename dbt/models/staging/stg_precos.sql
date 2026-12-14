-- Staging: uma linha por coleta, com tipos corretos e nomes padronizados.
-- Só limpeza: sem agregação e sem regra de negócio além da padronização.
with origem as (
    select * from {{ source('anp', 'precos_brutos') }}
),

limpo as (
    select
        -- CNPJ chega com e sem máscara (e às vezes com espaço): fica só com os 14 dígitos.
        regexp_replace(cnpj, '[^0-9]', '', 'g')                           as cnpj,
        upper(trim(revenda))                                              as revenda,
        upper(trim(municipio_norm))                                       as municipio,
        coalesce({{ padronizar_bairro('bairro') }}, 'NAO INFORMADO')      as bairro_padronizado,
        regexp_replace(cep, '[^0-9]', '', 'g')                            as cep,
        upper(trim(produto))                                              as produto_original,
        upper(strip_accents(trim(bandeira)))                              as bandeira_original,
        try_strptime(trim(data_coleta), '%d/%m/%Y')::date                 as data_coleta,
        try_cast(replace(trim(valor_venda), ',', '.') as decimal(10, 3))  as preco_venda,
        try_cast(replace(nullif(trim(valor_compra), ''), ',', '.') as decimal(10, 3)) as preco_compra,
        lower(trim(unidade))                                              as unidade_original,
        arquivo_origem
    from origem
    where upper(trim(municipio_norm)) = upper('{{ var("municipio") }}')
)

select
    l.cnpj,
    l.revenda,
    l.municipio,
    coalesce(dp.bairro_final, l.bairro_padronizado)                        as bairro,
    l.cep,
    -- Produto padronizado. "DIESEL" sem sufixo na ANP é o diesel S500.
    case l.produto_original
        when 'GASOLINA'            then 'GASOLINA_COMUM'
        when 'GASOLINA ADITIVADA'  then 'GASOLINA_ADITIVADA'
        when 'ETANOL'              then 'ETANOL'
        when 'DIESEL'              then 'DIESEL_S500'
        when 'DIESEL S500'         then 'DIESEL_S500'
        when 'DIESEL S10'          then 'DIESEL_S10'
        when 'DIESEL S50'          then 'DIESEL_S50'
        when 'GNV'                 then 'GNV'
        else l.produto_original    -- valor novo aparece no teste accepted_values
    end                                                                    as produto,
    l.produto_original,
    -- Rede: Petrobras Distribuidora virou Vibra Energia; as três grafias são a mesma rede.
    case
        when l.bandeira_original in ('PETROBRAS DISTRIBUIDORA S.A.', 'PETROBRAS DISTRIBUIDORA',
                                     'VIBRA ENERGIA', 'VIBRA') then 'VIBRA'
        else l.bandeira_original
    end                                                                    as bandeira,
    l.bandeira_original,
    case when l.bandeira_original = 'BRANCA' then 'BRANCA' else 'BANDEIRADA' end as tipo_bandeira,
    l.data_coleta,
    -- Semana ISO: começa na segunda-feira; o ano ISO pode diferir do ano civil na virada.
    date_trunc('week', l.data_coleta)::date                                as semana_inicio,
    isoyear(l.data_coleta)                                                 as ano_iso,
    weekofyear(l.data_coleta)                                              as semana_iso,
    date_trunc('month', l.data_coleta)::date                               as mes,
    date_trunc('quarter', l.data_coleta)::date                             as trimestre,
    l.preco_venda,
    l.preco_compra,
    -- Unidade chega como "R$ / litro", "R$ / m3" e "R$ / m³".
    case
        when l.unidade_original like '%litro%' then 'R$/LITRO'
        when l.unidade_original like '%m3%' or l.unidade_original like '%m³%' then 'R$/M3'
        else l.unidade_original
    end                                                                    as unidade,
    l.arquivo_origem
from limpo l
left join {{ ref('de_para_bairro') }} dp
    on dp.bairro_padronizado = l.bairro_padronizado
