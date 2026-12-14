{#
  Teste genérico: falha se algum preço estiver fora da faixa plausível.
  Faixa padrão nas variáveis preco_minimo / preco_maximo do dbt_project.yml;
  dá para trocar por coluna: preco_plausivel: {arguments: {minimo: 2, maximo: 10}}.
  Valores nulos não são checados aqui (isso é papel do not_null).
#}
{% test preco_plausivel(model, column_name, minimo=none, maximo=none) %}
    {%- set minimo = minimo if minimo is not none else var('preco_minimo') -%}
    {%- set maximo = maximo if maximo is not none else var('preco_maximo') -%}
    select {{ column_name }} as preco_fora_da_faixa
    from {{ model }}
    where {{ column_name }} is not null
      and ({{ column_name }} < {{ minimo }} or {{ column_name }} > {{ maximo }})
{% endtest %}
