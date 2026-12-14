-- Todo CNPJ precisa ter exatamente 14 dígitos depois da limpeza.
select cnpj, count(*) as linhas
from {{ ref('stg_precos') }}
where length(cnpj) <> 14
group by cnpj
