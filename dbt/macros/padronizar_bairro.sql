{#
  Padroniza o nome do bairro: sem acento, maiúsculo, sem ponto, abreviações por extenso
  (JD -> JARDIM, PQ/PRQ -> PARQUE, VL -> VILA, STA -> SANTA ...), espaços repetidos removidos.
  Casos que só se resolvem um a um ficam na seed de_para_bairro.csv.
#}
{% macro padronizar_bairro(coluna) %}
    {%- set abreviacoes = [
        ('JD', 'JARDIM'), ('PQ', 'PARQUE'), ('PRQ', 'PARQUE'), ('VL', 'VILA'),
        ('STA', 'SANTA'), ('STO', 'SANTO'), ('SRA', 'SENHORA'), ('NS', 'NOSSA SENHORA'),
        ('CHAC', 'CHACARA'), ('RES', 'RESIDENCIAL'), ('CJ', 'CONJUNTO'), ('DIST', 'DISTRITO'),
    ] -%}
    {%- set ns = namespace(expr="regexp_replace(upper(strip_accents(trim(" ~ coluna ~ "))), '[.]', ' ', 'g')") -%}
    {%- for curto, longo in abreviacoes -%}
        {%- set ns.expr = "regexp_replace(" ~ ns.expr ~ ", '\\b" ~ curto ~ "\\b', '" ~ longo ~ "', 'g')" -%}
    {%- endfor -%}
    nullif(trim(regexp_replace({{ ns.expr }}, '\s+', ' ', 'g')), '')
{% endmacro %}
