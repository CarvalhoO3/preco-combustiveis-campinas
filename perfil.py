"""Perfil dos dados de Campinas (fase 1: viabilidade).

Lê os Parquet gerados pelo baixar.py e imprime os números usados no PERFIL.md.
Também grava dados/perfil.json (fora do git) com os mesmos números.

Uso:
    python -I perfil.py
"""
import json
from pathlib import Path

import duckdb

PASTA = Path(__file__).resolve().parent
PARQUET = (PASTA / "dados" / "parquet").as_posix() + "/*.parquet"
MANIFESTO = PASTA / "dados" / "manifesto.json"
SAIDA = PASTA / "dados" / "perfil.json"

con = duckdb.connect()
# base de Campinas com campos limpos; semana começa na segunda-feira
con.execute(f"""
CREATE VIEW bruto AS SELECT * FROM read_parquet('{PARQUET}', union_by_name = true);
CREATE VIEW cps AS
SELECT
    regexp_replace(cnpj, '[^0-9]', '', 'g')                     AS cnpj,
    upper(trim(produto))                                        AS produto,
    upper(trim(bandeira))                                       AS bandeira,
    CASE WHEN upper(trim(bandeira)) = 'BRANCA' THEN 'branca'
         ELSE 'bandeirada' END                                  AS tipo_bandeira,
    upper(trim(strip_accents(bairro)))                          AS bairro,
    data::DATE                                                  AS data,
    date_trunc('week', data)::DATE                              AS semana,
    date_trunc('month', data)::DATE                             AS mes,
    year(data)                                                  AS ano,
    valor_venda_num                                             AS venda,
    valor_compra_num                                            AS compra,
    valor_venda, valor_compra, rua, numero, cep, unidade, arquivo_origem
FROM bruto
WHERE municipio_norm = 'CAMPINAS';
""")

R = {}


def q(nome, sql, mostrar=True):
    df = con.execute(sql).df()
    R[nome] = json.loads(df.to_json(orient="records", date_format="iso"))
    if mostrar:
        print(f"\n== {nome}")
        print(df.to_string(index=False, max_rows=80))
    return df


# 1. tamanho e período
q("geral", """
SELECT count(*) linhas, count(DISTINCT cnpj) postos, min(data) primeira, max(data) ultima,
       count(DISTINCT semana) semanas_com_coleta
FROM cps""")
q("rmc_por_municipio", """
SELECT municipio_norm, count(*) linhas, count(DISTINCT cnpj_revenda) postos
FROM (SELECT municipio_norm, regexp_replace(cnpj, '[^0-9]', '', 'g') cnpj_revenda FROM bruto)
GROUP BY 1 ORDER BY 2 DESC""")
q("por_ano", """
SELECT ano, count(*) linhas, count(DISTINCT cnpj) postos, count(DISTINCT semana) semanas,
       count(DISTINCT bairro) bairros
FROM cps GROUP BY 1 ORDER BY 1""")
q("produtos_por_ano", """
SELECT ano, produto, count(*) linhas, count(DISTINCT cnpj) postos
FROM cps GROUP BY 1, 2 ORDER BY 1, 2""")

# 2. postos por semana e por mês (gasolina comum, o produto mais coletado)
q("postos_por_semana_gasolina", """
WITH s AS (SELECT ano, semana, count(DISTINCT cnpj) n FROM cps
           WHERE produto = 'GASOLINA' GROUP BY 1, 2)
SELECT ano, count(*) semanas, min(n) minimo, round(median(n), 1) mediana,
       round(avg(n), 1) media, max(n) maximo
FROM s GROUP BY 1 ORDER BY 1""")
q("postos_por_mes_gasolina", """
WITH m AS (SELECT ano, mes, count(DISTINCT cnpj) n FROM cps
           WHERE produto = 'GASOLINA' GROUP BY 1, 2)
SELECT ano, min(n) minimo, round(median(n), 1) mediana, max(n) maximo
FROM m GROUP BY 1 ORDER BY 1""")
q("buracos_semanas", """
WITH todas AS (SELECT unnest(generate_series(
                   (SELECT min(semana) FROM cps), (SELECT max(semana) FROM cps),
                   INTERVAL 7 DAY))::DATE semana),
     tem AS (SELECT DISTINCT semana FROM cps WHERE produto = 'GASOLINA')
SELECT year(t.semana) ano, count(*) semanas_no_calendario,
       count(tem.semana) com_gasolina, count(*) - count(tem.semana) sem_coleta
FROM todas t LEFT JOIN tem USING (semana) GROUP BY 1 ORDER BY 1""")
q("dias_de_coleta_por_semana", """
WITH s AS (SELECT semana, count(DISTINCT data) dias FROM cps GROUP BY 1)
SELECT dias, count(*) semanas FROM s GROUP BY 1 ORDER BY 1""")

# 3. bandeira
q("bandeiras", """
SELECT bandeira, count(DISTINCT cnpj) postos, count(*) linhas
FROM cps GROUP BY 1 ORDER BY 2 DESC""")
q("tipo_bandeira_por_ano", """
SELECT ano, tipo_bandeira, count(DISTINCT cnpj) postos, count(*) linhas
FROM cps WHERE produto = 'GASOLINA' GROUP BY 1, 2 ORDER BY 1, 2""")
q("semanas_comparaveis_bandeira", """
WITH s AS (SELECT semana, tipo_bandeira, count(DISTINCT cnpj) n
           FROM cps WHERE produto = 'GASOLINA' GROUP BY 1, 2),
     p AS (SELECT semana, max(n) FILTER (tipo_bandeira = 'branca') br,
                  max(n) FILTER (tipo_bandeira = 'bandeirada') bd FROM s GROUP BY 1)
SELECT count(*) semanas, count(*) FILTER (br >= 1 AND bd >= 1) com_os_dois,
       count(*) FILTER (br >= 3 AND bd >= 3) com_3_de_cada,
       count(*) FILTER (br >= 5 AND bd >= 5) com_5_de_cada,
       round(median(br), 1) mediana_brancas_semana, round(median(bd), 1) mediana_bandeiradas_semana
FROM p""")
q("bairro_semana_bandeira", """
WITH s AS (SELECT semana, bairro,
                  count(DISTINCT cnpj) FILTER (tipo_bandeira = 'branca') br,
                  count(DISTINCT cnpj) FILTER (tipo_bandeira = 'bandeirada') bd
           FROM cps WHERE produto = 'GASOLINA' GROUP BY 1, 2)
SELECT count(*) pares_bairro_semana, count(*) FILTER (br >= 1 AND bd >= 1) com_os_dois,
       count(DISTINCT bairro) FILTER (br >= 1 AND bd >= 1) bairros_com_os_dois,
       count(DISTINCT semana) FILTER (br >= 1 AND bd >= 1) semanas_com_algum_par
FROM s""")
q("postos_que_trocaram_bandeira", """
WITH t AS (SELECT cnpj, count(DISTINCT tipo_bandeira) tipos, count(DISTINCT bandeira) nomes
           FROM cps GROUP BY 1)
SELECT count(*) postos, count(*) FILTER (tipos > 1) mudou_branca_bandeirada,
       count(*) FILTER (nomes > 1) mudou_de_bandeira
FROM t""")
q("diferenca_bruta_branca", """
WITH s AS (SELECT semana, tipo_bandeira, avg(venda) p FROM cps
           WHERE produto = 'GASOLINA' GROUP BY 1, 2),
     p AS (SELECT semana, max(p) FILTER (tipo_bandeira = 'branca') br,
                  max(p) FILTER (tipo_bandeira = 'bandeirada') bd FROM s GROUP BY 1)
SELECT year(semana) ano, count(*) FILTER (br IS NOT NULL AND bd IS NOT NULL) semanas,
       round(avg(br - bd), 3) dif_media_reais, round(avg(br / bd - 1) * 100, 2) dif_media_pct,
       count(*) FILTER (br < bd) branca_mais_barata
FROM p WHERE br IS NOT NULL AND bd IS NOT NULL GROUP BY 1 ORDER BY 1""")

# 4. bairros
q("bairros_resumo", """
WITH b AS (SELECT bairro, count(DISTINCT cnpj) postos, count(DISTINCT mes) meses
           FROM cps WHERE produto = 'GASOLINA' GROUP BY 1)
SELECT count(*) bairros, count(*) FILTER (postos >= 3) com_3_postos_ou_mais,
       count(*) FILTER (postos >= 5) com_5_ou_mais,
       count(*) FILTER (postos = 1) com_1_posto,
       (SELECT count(DISTINCT mes) FROM cps) meses_total,
       count(*) FILTER (meses >= 0.8 * (SELECT count(DISTINCT mes) FROM cps)) presentes_em_80pct_dos_meses
FROM b""")
q("bairros_top", """
SELECT bairro, count(DISTINCT cnpj) postos, count(DISTINCT semana) semanas, count(*) linhas
FROM cps WHERE produto = 'GASOLINA' GROUP BY 1 ORDER BY 2 DESC LIMIT 25""")
q("bairros_estaveis_ano", """
WITH b AS (SELECT bairro, ano, count(DISTINCT cnpj) postos FROM cps
           WHERE produto = 'GASOLINA' GROUP BY 1, 2)
SELECT ano, count(*) bairros, count(*) FILTER (postos >= 3) bairros_3_postos
FROM b GROUP BY 1 ORDER BY 1""")
q("bairros_grafia", """
SELECT count(DISTINCT trim(bairro)) bairro_original, count(DISTINCT bairro) bairro_normalizado,
       count(*) FILTER (bairro IS NULL OR bairro = '') sem_bairro
FROM (SELECT bairro FROM bruto WHERE municipio_norm = 'CAMPINAS')""")
q("cep_por_bairro", """
SELECT count(DISTINCT cnpj) postos, count(DISTINCT cep) ceps,
       count(*) FILTER (cep IS NULL OR trim(cep) = '') sem_cep
FROM cps""")

# 5. nulos e valores estranhos
q("vazios_por_coluna", """
SELECT ano,
  count(*) linhas,
  count(*) FILTER (cnpj = '') cnpj, count(*) FILTER (trim(coalesce(rua, '')) = '') rua,
  count(*) FILTER (trim(coalesce(numero, '')) = '') numero,
  count(*) FILTER (bairro IS NULL OR bairro = '') bairro,
  count(*) FILTER (trim(coalesce(cep, '')) = '') cep,
  count(*) FILTER (bandeira IS NULL OR bandeira = '') bandeira,
  count(*) FILTER (venda IS NULL) venda_nula,
  count(*) FILTER (trim(coalesce(valor_venda, '')) <> '' AND venda IS NULL) venda_ilegivel,
  count(*) FILTER (compra IS NOT NULL) compra_preenchida,
  count(*) FILTER (data IS NULL) data_nula
FROM cps GROUP BY 1 ORDER BY 1""")
q("faixa_precos", """
SELECT produto, min(venda) minimo, quantile_cont(venda, 0.001) p0_1,
       median(venda) mediana, quantile_cont(venda, 0.999) p99_9, max(venda) maximo,
       any_value(unidade) unidade
FROM cps GROUP BY 1 ORDER BY 1""")
q("fora_da_curva", """
WITH s AS (SELECT *, median(venda) OVER (PARTITION BY produto, mes) med FROM cps)
SELECT produto, count(*) FILTER (venda > med * 1.25 OR venda < med * 0.75) fora_25pct_mediana_mes,
       count(*) linhas
FROM s GROUP BY 1 ORDER BY 1""")
q("repetidos", """
SELECT count(*) grupos_repetidos, sum(n) linhas_envolvidas,
       count(*) FILTER (precos > 1) com_preco_diferente
FROM (SELECT cnpj, produto, data, count(*) n, count(DISTINCT venda) precos FROM cps
      GROUP BY 1, 2, 3 HAVING count(*) > 1)""")
q("mais_de_uma_coleta_semana", """
SELECT count(*) FILTER (n > 1) posto_produto_semana_com_2_ou_mais, count(*) total
FROM (SELECT cnpj, produto, semana, count(*) n FROM cps GROUP BY 1, 2, 3)""")

# 6. valor de compra
q("valor_compra", """
SELECT ano, count(*) FILTER (compra IS NOT NULL) com_compra, count(*) linhas,
       count(DISTINCT cnpj) FILTER (compra IS NOT NULL) postos_com_compra,
       max(data) FILTER (compra IS NOT NULL) ultima_data_com_compra
FROM cps GROUP BY 1 ORDER BY 1""")
q("valor_compra_produto", """
SELECT produto, count(*) com_compra, count(DISTINCT cnpj) postos, count(DISTINCT semana) semanas,
       round(median(venda - compra), 3) margem_mediana, min(data) de, max(data) ate,
       count(*) FILTER (compra >= venda) compra_maior_igual_venda
FROM cps WHERE compra IS NOT NULL GROUP BY 1 ORDER BY 1""")

# 7. etanol x gasolina (média semanal da cidade)
q("etanol_70", """
WITH s AS (SELECT semana, avg(venda) FILTER (produto = 'ETANOL') e,
                  avg(venda) FILTER (produto = 'GASOLINA') g,
                  count(DISTINCT cnpj) FILTER (produto = 'ETANOL') ne,
                  count(DISTINCT cnpj) FILTER (produto = 'GASOLINA') ng
           FROM cps GROUP BY 1)
SELECT year(semana) ano, count(*) FILTER (e IS NOT NULL AND g IS NOT NULL) semanas,
       count(*) FILTER (e / g <= 0.70) semanas_etanol_compensa,
       round(min(e / g), 3) menor_razao, round(max(e / g), 3) maior_razao,
       round(median(ne), 0) mediana_postos_etanol
FROM s GROUP BY 1 ORDER BY 1""")
q("etanol_70_mesmo_posto", """
WITH p AS (SELECT cnpj, semana, avg(venda) FILTER (produto = 'ETANOL') e,
                  avg(venda) FILTER (produto = 'GASOLINA') g FROM cps GROUP BY 1, 2)
SELECT count(*) FILTER (e IS NOT NULL AND g IS NOT NULL) posto_semana_com_os_dois,
       round(100.0 * count(*) FILTER (e / g <= 0.70) /
             count(*) FILTER (e IS NOT NULL AND g IS NOT NULL), 1) pct_etanol_compensa
FROM p""")

# 8. painel: o mesmo posto aparece em semanas seguidas? (pergunta d)
q("continuidade_posto", """
WITH s AS (SELECT DISTINCT cnpj, semana FROM cps WHERE produto = 'GASOLINA'),
     l AS (SELECT cnpj, semana, lag(semana) OVER (PARTITION BY cnpj ORDER BY semana) ant FROM s)
SELECT count(*) observacoes,
       round(100.0 * count(*) FILTER (semana - ant = 7) / count(*), 1) pct_viu_semana_anterior,
       round(100.0 * count(*) FILTER (semana - ant <= 28) / count(*), 1) pct_viu_ate_4_semanas_antes,
       round(median(semana - ant), 0) mediana_dias_entre_coletas
FROM l""")
q("semanas_por_posto", """
WITH p AS (SELECT cnpj, count(DISTINCT semana) semanas, min(semana) de, max(semana) ate
           FROM cps WHERE produto = 'GASOLINA' GROUP BY 1)
SELECT count(*) postos, round(median(semanas), 0) mediana_semanas,
       count(*) FILTER (semanas >= 52) postos_52_semanas_ou_mais,
       count(*) FILTER (semanas >= 104) postos_104_ou_mais,
       count(*) FILTER (semanas < 10) postos_menos_de_10
FROM p""")
q("altas_da_media", """
WITH s AS (SELECT semana, avg(venda) p FROM cps WHERE produto = 'GASOLINA' GROUP BY 1),
     v AS (SELECT semana, p / lag(p) OVER (ORDER BY semana) - 1 var,
                  semana - lag(semana) OVER (ORDER BY semana) gap FROM s)
SELECT count(*) FILTER (var >= 0.02 AND gap = 7) altas_2pct_semana,
       count(*) FILTER (var >= 0.03 AND gap = 7) altas_3pct_semana,
       count(*) FILTER (gap = 7) pares_de_semanas_seguidas
FROM v""")

# 9. formatos por arquivo (do manifesto)
if MANIFESTO.exists():
    manifesto = json.loads(MANIFESTO.read_text("utf-8"))
    formatos = {}
    for ident, info in sorted(manifesto.items()):
        for m in info["membros"]:
            chave = (m["codificacao"], m["separador"], " | ".join(m["colunas_originais"]))
            formatos.setdefault(chave, []).append(ident)
    R["formatos"] = [{"codificacao": k[0], "separador": k[1], "colunas": k[2], "arquivos": v}
                     for k, v in formatos.items()]
    print("\n== formatos")
    for f in R["formatos"]:
        print(f"{f['codificacao']} '{f['separador']}' {len(f['arquivos'])} arquivos "
              f"({f['arquivos'][0]} .. {f['arquivos'][-1]})\n   {f['colunas']}")
q("unidades", "SELECT produto, unidade, count(*) n FROM cps GROUP BY 1, 2 ORDER BY 1")
q("formato_valor", """
SELECT arquivo_origem, any_value(valor_venda) exemplo_venda, any_value(data) exemplo_data,
       count(*) linhas
FROM cps GROUP BY 1 ORDER BY 1""", mostrar=False)

SAIDA.write_text(json.dumps(R, ensure_ascii=False, indent=1, default=str), "utf-8")
print(f"\ngravado {SAIDA}")
