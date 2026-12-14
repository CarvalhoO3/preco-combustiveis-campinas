"""Exporta os marts do dbt para Parquet e CSV pequenos, para o painel e o Power BI lerem sem token.

Lê do mesmo banco em que o dbt gravou:
  - alvo motherduck: quando DBT_TARGET=motherduck (token só pela variável MOTHERDUCK_TOKEN);
  - alvo local: arquivo .duckdb (DBT_DUCKDB_PATH, padrão dbt/combustivel.duckdb).

Uso: python scripts/exportar_marts.py <pasta_saida>
"""
import os
import sys
from pathlib import Path

import duckdb

MARTS = ["mart_bandeira_semana", "mart_bairro_trimestre", "mart_etanol_paridade", "mart_margem"]

saida = Path(sys.argv[1] if len(sys.argv) > 1 else "publicar/dados")
saida.mkdir(parents=True, exist_ok=True)

if os.environ.get("DBT_TARGET") == "motherduck":
    banco = os.environ.get("MOTHERDUCK_BANCO", "combustivel_campinas")
    con = duckdb.connect(f"md:{banco}",
                         config={"motherduck_token": os.environ["MOTHERDUCK_TOKEN"]})
else:
    con = duckdb.connect(os.environ.get("DBT_DUCKDB_PATH", "dbt/combustivel.duckdb"), read_only=True)

# O site não mostra nome de bairro. No mart de bairros, só entram os bairros regulares (2 postos ou
# mais em pelo menos metade dos trimestres, contado na gasolina comum, como em sql/06) e cada um
# vira o mesmo código do analise.py: B01, B02... pela ordem alfabética do nome.
BAIRRO_COM_CODIGO = """
with trimestres as (select count(distinct trimestre) as total from main.mart_bairro_trimestre),
regulares as (
    select bairro, 'B' || lpad(cast(row_number() over (order by bairro) as varchar), 2, '0') as codigo
    from main.mart_bairro_trimestre
    where produto = 'GASOLINA_COMUM'
    group by bairro
    having count(*) >= (select total from trimestres) / 2.0
)
select cast(m.trimestre as varchar) || '|' || r.codigo || '|' || m.produto as id_trimestre_bairro_produto,
       m.trimestre, m.trimestre_rotulo, r.codigo as bairro, m.produto, m.qtd_postos, m.preco_medio,
       m.preco_mediano, m.preco_medio_cidade, m.diferenca_cidade_pct
from main.mart_bairro_trimestre m
join regulares r using (bairro)
"""

for mart in MARTS:
    consulta = BAIRRO_COM_CODIGO if mart == "mart_bairro_trimestre" else f"select * from main.{mart}"
    for formato, opcoes in (("parquet", "format parquet"), ("csv", "format csv, header true")):
        arquivo = (saida / f"{mart}.{formato}").as_posix()
        con.execute(f"copy (select * from ({consulta}) order by all) to '{arquivo}' ({opcoes})")
    linhas = con.execute(f"select count(*) from ({consulta})").fetchone()[0]
    print(f"{mart}: {linhas} linhas exportadas")
con.close()
