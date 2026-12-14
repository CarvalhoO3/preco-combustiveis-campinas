"""Fase 3: análise estatística dos preços de combustível em Campinas.

Lê o banco que o dbt montou (dbt/combustivel.duckdb), roda as consultas comentadas da pasta
sql/ e grava:
  - resultados/*.csv: tabelas para o painel e o Power BI (ponto como separador decimal);
  - resultados/numeros.json: cada número que o texto usa, com o valor e o texto em pt-BR.

Uso: python analise.py   (depois de `dbt build`)
Caminho do banco: variável DBT_DUCKDB_PATH (padrão dbt/combustivel.duckdb).

Regras: semente fixa; nenhuma frase de causa; todo intervalo é de 95%.
"""
import json
import math
import os
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import yaml

SEMENTE = 20261214
RAIZ = Path(__file__).resolve().parent
BANCO = Path(os.environ.get("DBT_DUCKDB_PATH", RAIZ / "dbt" / "combustivel.duckdb"))
SAIDA = RAIZ / "resultados"
PRODUTOS = {"GASOLINA_COMUM": "gasolina", "ETANOL": "etanol"}
B = 5000                 # reamostragens do bootstrap
BLOCO_SEMANAS = 26       # tamanho do bloco do bootstrap por semanas (ver DECISOES.md); 8 e outros na sensibilidade
LIMITE_ALTA = 0.02       # pergunta d: alta de 2% ou mais na média da cidade
JANELA_REPASSE = 3       # semanas depois da alta
JANELA_ANTES = 4         # pergunta d: última visita do posto até 4 semanas antes da alta
MIN_POSTOS_BAIRRO = 4    # pergunta c: com menos postos no bairro, não afirmo acima/abaixo

rng = np.random.default_rng(SEMENTE)
numeros: dict = {}


# ---------------------------------------------------------------- formatação pt-BR
def _br(x: float, casas: int) -> str:
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fmt(valor, tipo: str, casas: int) -> str:
    if tipo == "reais":
        return ("-" if valor < 0 else "") + "R$ " + _br(abs(valor), casas)
    if tipo == "pct":           # valor em fração (0,079 -> 7,9%)
        return _br(100 * valor, casas) + "%"
    if tipo == "p":             # p-valor: abaixo de 0,001 não arredonda para zero
        return "< 0,001" if valor < 0.001 else _br(valor, casas)
    return _br(valor, casas)


def guardar(caminho: str, valor, tipo: str = "num", casas: int = 0):
    """Grava em numeros.json: chave com pontos vira dicionário aninhado."""
    if isinstance(valor, (np.integer,)):
        valor = int(valor)
    if isinstance(valor, (np.floating,)):
        valor = float(valor)
    item = {"valor": round(valor, 6) if isinstance(valor, float) else valor,
            "texto": fmt(valor, tipo, casas)}
    if tipo in ("reais", "pct") and isinstance(valor, float) and valor < 0:
        item["texto_sem_sinal"] = fmt(abs(valor), tipo, casas)
    no = numeros
    partes = caminho.split(".")
    for p in partes[:-1]:
        no = no.setdefault(p, {})
    no[partes[-1]] = item


def consulta(con, arquivo: str) -> pd.DataFrame:
    return con.sql((RAIZ / "sql" / arquivo).read_text(encoding="utf-8")).df()


def p_normal(z: float) -> float:
    return math.erfc(abs(z) / math.sqrt(2))


# ---------------------------------------------------------------- bootstrap
def bootstrap_blocos(soma: np.ndarray, qtd: np.ndarray, bloco: int = BLOCO_SEMANAS, b: int = B):
    """Bootstrap de blocos móveis sobre semanas CONSECUTIVAS do calendário.

    soma[i] e qtd[i]: soma das diferenças e número de pares na semana i (zero quando não houve).
    Devolve o intervalo de 95% da média (soma total / pares totais).
    """
    t = len(soma)
    bloco = min(bloco, t)
    n_blocos = math.ceil(t / bloco)
    inicios = rng.integers(0, t - bloco + 1, size=(b, n_blocos))
    idx = (inicios[:, :, None] + np.arange(bloco)).reshape(b, -1)[:, :t]
    num, den = soma[idx].sum(axis=1), qtd[idx].sum(axis=1)
    medias = num[den > 0] / den[den > 0]
    return np.percentile(medias, [2.5, 97.5])


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    ra, rb = pd.Series(a).rank().to_numpy(), pd.Series(b).rank().to_numpy()
    return float(np.corrcoef(ra, rb)[0, 1])


def spearman_com_teste(a, b, n_perm: int = 10000):
    """Spearman, p-valor por permutação (bilateral) e intervalo por bootstrap dos bairros."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    rho = spearman(a, b)
    # permutar os valores de b é o mesmo que permutar os postos dele no ranking
    ra, rb = pd.Series(a).rank().to_numpy(), pd.Series(b).rank().to_numpy()
    perm = np.array([np.corrcoef(ra, rng.permutation(rb))[0, 1] for _ in range(n_perm)])
    p = (np.sum(np.abs(perm) >= abs(rho) - 1e-12) + 1) / (n_perm + 1)
    boot = []
    for _ in range(2000):
        i = rng.integers(0, len(a), len(a))
        if np.unique(a[i]).size > 1 and np.unique(b[i]).size > 1:
            boot.append(spearman(a[i], b[i]))
    lo, hi = np.percentile(boot, [2.5, 97.5])
    return rho, p, lo, hi


# ---------------------------------------------------------------- efeito fixo duplo
def tirar_medias(v: np.ndarray, g1: np.ndarray, g2: np.ndarray, tol=1e-10, max_iter=5000):
    """Remove as médias por g1 (posto) e por g2 (semana) até convergir (projeções alternadas)."""
    v = v.astype(float).copy()
    n1, n2 = g1.max() + 1, g2.max() + 1
    c1, c2 = np.bincount(g1, minlength=n1), np.bincount(g2, minlength=n2)
    for _ in range(max_iter):
        v -= (np.bincount(g1, v, n1) / c1)[g1]
        m2 = np.bincount(g2, v, n2) / c2
        v -= m2[g2]
        if np.max(np.abs(m2)) < tol:
            break
    return v


def efeito_fixo(y, x, posto, semana):
    """Coeficiente de x com efeito fixo de posto e de semana; erro-padrão agrupado por posto."""
    yd, xd = tirar_medias(y, posto, semana), tirar_medias(x, posto, semana)
    if xd @ xd < 1e-9:
        return float("nan"), float("nan")
    beta = float(xd @ yd / (xd @ xd))
    u = yd - beta * xd
    g = posto.max() + 1
    s = np.bincount(posto, xd * u, g)
    n, k = len(y), 1 + (semana.max() + 1)   # efeito de posto fica dentro do grupo (não conta)
    var = (g / (g - 1)) * ((n - 1) / (n - k)) * float(s @ s) / float(xd @ xd) ** 2
    return beta, math.sqrt(var)


def codigos(serie: pd.Series) -> np.ndarray:
    return pd.factorize(serie)[0]


# ================================================================= início
SAIDA.mkdir(exist_ok=True)
con = duckdb.connect(str(BANCO), read_only=True)
# uma thread só: com várias, a ordem das somas muda e o último dígito das médias varia entre execuções
con.execute("SET threads = 1")
guardar("geral.semente", SEMENTE)
guardar("geral.reamostragens_bootstrap", B, casas=0)
guardar("geral.bloco_semanas", BLOCO_SEMANAS)
guardar("geral.parametros.limite_alta", LIMITE_ALTA, "pct", 0)
guardar("geral.parametros.semanas_antes", JANELA_ANTES)
guardar("geral.parametros.semanas_depois", JANELA_REPASSE)
guardar("geral.parametros.limite_paridade", 0.70, "pct", 0)

painel = consulta(con, "03_painel_posto_semana.sql")
painel["semana_inicio"] = pd.to_datetime(painel["semana_inicio"])
guardar("geral.postos", painel["cnpj"].nunique())
guardar("geral.semanas_com_coleta", painel["semana_inicio"].nunique())
numeros["geral"]["primeira_semana"] = {"valor": str(painel["semana_inicio"].min().date()),
                                       "texto": painel["semana_inicio"].min().strftime("%d/%m/%Y")}
numeros["geral"]["ultima_semana"] = {"valor": str(painel["semana_inicio"].max().date()),
                                     "texto": painel["semana_inicio"].max().strftime("%d/%m/%Y")}

# ---------------------------------------------------------------- diesel fora
diesel = consulta(con, "09_diesel_fora_da_curva.sql").set_index("periodo")
# o limite vem da variável do dbt que o int_diesel_outliers usa
limite_diesel = yaml.safe_load((RAIZ / "dbt" / "dbt_project.yml").read_text(encoding="utf-8"))["vars"]["limite_outlier_diesel"]
guardar("diesel.limite_acima_da_mediana", float(limite_diesel), "pct", 0)
for periodo in ("desde_2023", "todo_periodo"):
    fora, total = diesel.loc[periodo, ["coletas_fora_da_curva", "coletas_diesel"]]
    guardar(f"diesel.{periodo}.coletas_fora_da_curva", int(fora))
    guardar(f"diesel.{periodo}.coletas_diesel", int(total))
    guardar(f"diesel.{periodo}.pct_fora_da_curva", fora / total, "pct", 1)

# ================================================================= a) bandeira
pares = consulta(con, "01_bandeira_mesmo_bairro_semana.sql")
pares["semana_inicio"] = pd.to_datetime(pares["semana_inicio"])
calendario = pd.date_range(painel["semana_inicio"].min(), painel["semana_inicio"].max(), freq="7D")

linhas_ano, linhas_semana, sens = [], [], []
for produto, nome in PRODUTOS.items():
    d = pares[pares["produto"] == produto]
    # série semanal do calendário inteiro (semana sem par fica com zero pares)
    sem = d.groupby("semana_inicio").agg(soma=("diferenca", "sum"), pares=("diferenca", "size"),
                                         bandeirada=("preco_bandeirada", "mean"))
    sem = sem.reindex(calendario, fill_value=0)
    sem.index.name = "semana_inicio"
    # autocorrelação da diferença semanal no calendário (semana sem par fica fora da conta):
    # é ela que justifica reamostrar blocos de semanas seguidas (ver DECISOES.md)
    dif_semana = (sem["soma"] / sem["pares"]).where(sem["pares"] > 0)
    for k in (1, 13):
        guardar(f"a_bandeira.autocorrelacao.{nome}.defasagem_{k}_semanas", float(dif_semana.autocorr(k)), "num", 2)
    for ano in ["total"] + sorted(d["ano_iso"].unique().tolist()):
        if ano == "total":
            s, sub = sem, d
        else:
            # dentro do ano: semanas consecutivas do calendário daquele ano
            anos_cal = pd.Series(sem.index.isocalendar().year.to_numpy(), index=sem.index)
            s = sem[anos_cal == ano]
            sub = d[d["ano_iso"] == ano]
        media = sub["diferenca"].mean()
        lo, hi = bootstrap_blocos(s["soma"].to_numpy(), s["pares"].to_numpy())
        pct = media / sub["preco_bandeirada"].mean()
        linhas_ano.append({
            "produto": produto, "ano": ano, "pares_bairro_semana": len(sub),
            "semanas": sub["semana_inicio"].nunique(), "bairros": sub["bairro"].nunique(),
            "diferenca_media_reais": media, "ic95_inf": lo, "ic95_sup": hi,
            "diferenca_media_pct": pct,
            "pct_pares_branca_mais_barata": (sub["diferenca"] < 0).mean(),
        })
        chave = f"a_bandeira.mesmo_bairro_semana.{nome}.{ano}"
        guardar(f"{chave}.pares", len(sub))
        guardar(f"{chave}.semanas", sub["semana_inicio"].nunique())
        guardar(f"{chave}.diferenca_media", media, "reais", 2)
        guardar(f"{chave}.ic95_inf", lo, "reais", 2)
        guardar(f"{chave}.ic95_sup", hi, "reais", 2)
        guardar(f"{chave}.diferenca_pct", pct, "pct", 1)
        guardar(f"{chave}.pct_pares_branca_mais_barata", (sub["diferenca"] < 0).mean(), "pct", 0)
        if ano == "total":
            guardar(f"a_bandeira.mesmo_bairro_semana.{nome}.total.bairros", sub["bairro"].nunique())
            # sensibilidade ao tamanho do bloco e comparação com o intervalo ingênuo (pares independentes)
            for bloco in (1, 4, 8, 13, 26):
                lo_b, hi_b = bootstrap_blocos(s["soma"].to_numpy(), s["pares"].to_numpy(), bloco=bloco)
                sens.append({"produto": produto, "bloco_semanas": bloco, "ic95_inf": lo_b, "ic95_sup": hi_b})
                guardar(f"a_bandeira.sensibilidade.{nome}.bloco_{bloco}.ic95_inf", lo_b, "reais", 2)
                guardar(f"a_bandeira.sensibilidade.{nome}.bloco_{bloco}.ic95_sup", hi_b, "reais", 2)
            ep_ing = sub["diferenca"].std(ddof=1) / math.sqrt(len(sub))
            sens.append({"produto": produto, "bloco_semanas": "ingenuo_pares_independentes",
                         "ic95_inf": media - 1.96 * ep_ing, "ic95_sup": media + 1.96 * ep_ing})
            guardar(f"a_bandeira.sensibilidade.{nome}.ingenuo.ic95_inf", media - 1.96 * ep_ing, "reais", 2)
            guardar(f"a_bandeira.sensibilidade.{nome}.ingenuo.ic95_sup", media + 1.96 * ep_ing, "reais", 2)
    sem_ok = sem[sem["pares"] > 0]
    for semana, r in sem_ok.iterrows():
        linhas_semana.append({"produto": produto, "semana_inicio": semana.date(), "pares": int(r["pares"]),
                              "diferenca_media_reais": r["soma"] / r["pares"]})

pd.DataFrame(linhas_ano).to_csv(SAIDA / "a_bandeira_mesmo_bairro_por_ano.csv", index=False)
pd.DataFrame(linhas_semana).to_csv(SAIDA / "a_bandeira_mesmo_bairro_semanal.csv", index=False)
pd.DataFrame(sens).to_csv(SAIDA / "a_bandeira_sensibilidade_bloco.csv", index=False)

# --- a) teste mais forte: postos que trocaram de bandeira
trocas = consulta(con, "02_postos_que_trocaram.sql")
guardar("a_bandeira.trocas.postos_que_trocaram", trocas["cnpj"].nunique())
guardar("a_bandeira.trocas.trocas_registradas", len(trocas))
guardar("a_bandeira.trocas.para_branca", int((trocas["para_tipo"] == "BRANCA").sum()))
guardar("a_bandeira.trocas.para_bandeirada", int((trocas["para_tipo"] == "BANDEIRADA").sum()))

linhas_fe = []
for produto, nome in PRODUTOS.items():
    p = painel[painel["produto"] == produto].reset_index(drop=True)
    y, x = p["preco"].to_numpy(), p["branca"].to_numpy(float)
    g_posto, g_semana = codigos(p["cnpj"]), codigos(p["semana_inicio"])
    beta, ep = efeito_fixo(y, x, g_posto, g_semana)
    lo, hi = beta - 1.96 * ep, beta + 1.96 * ep
    pval = p_normal(beta / ep)
    # conferência: bootstrap por posto (reamostra postos inteiros e refaz o efeito fixo)
    linhas_por_posto = [np.flatnonzero(g_posto == i) for i in range(g_posto.max() + 1)]
    betas = []
    for _ in range(999):
        escolha = rng.integers(0, len(linhas_por_posto), len(linhas_por_posto))
        idx = np.concatenate([linhas_por_posto[i] for i in escolha])
        novo_posto = np.repeat(np.arange(len(escolha)), [len(linhas_por_posto[i]) for i in escolha])
        b_beta = efeito_fixo(y[idx], x[idx], novo_posto, codigos(pd.Series(g_semana[idx])))[0]
        if math.isfinite(b_beta):   # amostra sem nenhum posto que trocou não informa o efeito
            betas.append(b_beta)
    blo, bhi = np.percentile(betas, [2.5, 97.5])
    trocou = p.loc[p["trocou"], "cnpj"].nunique()
    linhas_fe.append({"produto": produto, "coeficiente_branca_reais": beta, "erro_padrao_posto": ep,
                      "ic95_inf": lo, "ic95_sup": hi, "p_valor": pval,
                      "ic95_bootstrap_posto_inf": blo, "ic95_bootstrap_posto_sup": bhi,
                      "observacoes": len(p), "postos": p["cnpj"].nunique(),
                      "postos_que_trocaram_com_este_produto": trocou})
    chave = f"a_bandeira.efeito_fixo.{nome}"
    guardar(f"{chave}.coeficiente", beta, "reais", 2)
    guardar(f"{chave}.ic95_inf", lo, "reais", 2)
    guardar(f"{chave}.ic95_sup", hi, "reais", 2)
    guardar(f"{chave}.p_valor", pval, "p", 3)
    guardar(f"{chave}.ic95_bootstrap_inf", blo, "reais", 2)
    guardar(f"{chave}.ic95_bootstrap_sup", bhi, "reais", 2)
    guardar(f"{chave}.observacoes", len(p))
    guardar(f"{chave}.postos_que_trocaram", trocou)
pd.DataFrame(linhas_fe).to_csv(SAIDA / "a_bandeira_efeito_fixo.csv", index=False)

# ================================================================= b) etanol
etanol = consulta(con, "07_etanol_paridade.sql")
etanol["semana_inicio"] = pd.to_datetime(etanol["semana_inicio"])
# intervalo da razão em cada semana: reamostra os postos de etanol e de gasolina daquela semana
pw = painel.pivot_table(index=["semana_inicio", "cnpj"], columns="produto", values="preco").reset_index()
ic_semana = {}
for semana, g in pw.groupby("semana_inicio"):
    e, gas = g["ETANOL"].dropna().to_numpy(), g["GASOLINA_COMUM"].dropna().to_numpy()
    if len(e) == 0 or len(gas) == 0:
        continue
    re = e[rng.integers(0, len(e), (2000, len(e)))].mean(axis=1)
    rg = gas[rng.integers(0, len(gas), (2000, len(gas)))].mean(axis=1)
    ic_semana[semana] = np.percentile(re / rg, [2.5, 97.5])
etanol["ic95_inf"] = etanol["semana_inicio"].map(lambda s: ic_semana[s][0])
etanol["ic95_sup"] = etanol["semana_inicio"].map(lambda s: ic_semana[s][1])
etanol["classificacao"] = np.select(
    [etanol["ic95_sup"] <= 0.70, etanol["ic95_inf"] > 0.70],
    ["compensou_com_folga", "nao_compensou_com_folga"], "perto_do_limite")
etanol["compensa_pareada"] = etanol["razao_pareada"] <= 0.70
etanol.to_csv(SAIDA / "b_etanol_semanal.csv", index=False)

linhas_b = []
for ano in ["total"] + sorted(etanol["ano_iso"].unique().tolist()):
    sub = etanol if ano == "total" else etanol[etanol["ano_iso"] == ano]
    linha = {"ano": ano, "semanas": len(sub), "semanas_compensou": int(sub["etanol_compensa"].sum()),
             "pct_semanas_compensou": sub["etanol_compensa"].mean(),
             "semanas_compensou_pareada": int(sub["compensa_pareada"].sum()),
             "semanas_com_folga": int((sub["classificacao"] == "compensou_com_folga").sum()),
             "semanas_perto_do_limite": int((sub["classificacao"] == "perto_do_limite").sum()),
             "razao_mediana": sub["razao_mart"].median()}
    linhas_b.append(linha)
    chave = f"b_etanol.{ano}"
    guardar(f"{chave}.semanas", linha["semanas"])
    guardar(f"{chave}.semanas_compensou", linha["semanas_compensou"])
    guardar(f"{chave}.pct_semanas_compensou", linha["pct_semanas_compensou"], "pct", 0)
    guardar(f"{chave}.semanas_compensou_pareada", linha["semanas_compensou_pareada"])
    guardar(f"{chave}.semanas_com_folga", linha["semanas_com_folga"])
    guardar(f"{chave}.semanas_perto_do_limite", linha["semanas_perto_do_limite"])
    guardar(f"{chave}.razao_mediana", linha["razao_mediana"], "pct", 1)
pd.DataFrame(linhas_b).to_csv(SAIDA / "b_etanol_por_ano.csv", index=False)

# ================================================================= c) bairros
bt_todos = consulta(con, "06_bairro_posto_trimestre.sql")
bt_todos["trimestre"] = pd.to_datetime(bt_todos["trimestre"])
bt = bt_todos[bt_todos["bairro_regular"]]
guardar("c_bairros.bairros_regulares", bt["bairro"].nunique())
guardar("c_bairros.trimestres", bt_todos["trimestre"].nunique())
guardar("c_bairros.minimo_postos_para_leitura", MIN_POSTOS_BAIRRO)

# O repositório não cita bairro por nome: cada bairro regular vira um código (B01, B02...) pela
# ordem alfabética do nome. A tabela código -> nome fica só em dados/, que está fora do Git.
codigo_bairro = {nome: f"B{i:02d}" for i, nome in enumerate(sorted(bt["bairro"].unique()), start=1)}
(RAIZ / "dados").mkdir(exist_ok=True)
pd.DataFrame({"codigo": list(codigo_bairro.values()), "bairro": list(codigo_bairro)}).to_csv(
    RAIZ / "dados" / "bairros_codigos.csv", index=False)


def dif_bairro(df: pd.DataFrame) -> tuple[float, float]:
    """Média, entre trimestres com 2+ postos, da diferença do bairro para a mediana da cidade."""
    q = df.groupby("trimestre").agg(preco=("preco_posto", "mean"), med=("mediana_cidade", "first"),
                                    n=("cnpj", "size"))
    q = q[q["n"] >= 2]
    return float((q["preco"] / q["med"] - 1).mean()), float((q["preco"] - q["med"]).mean())


def boot_bairro(g: pd.DataFrame, b: int = 2000) -> np.ndarray:
    """Reamostra os postos do bairro (posto inteiro, com todos os trimestres dele) e refaz dif_bairro.

    Mesma conta de dif_bairro, em matriz posto x trimestre (NaN onde o posto não foi coletado).
    """
    m = g.pivot(index="cnpj", columns="trimestre", values="preco_posto")
    med = g.groupby("trimestre")["mediana_cidade"].first().reindex(m.columns).to_numpy()
    valores = m.to_numpy()
    amostra = valores[rng.integers(0, len(valores), (b, len(valores)))]   # b x postos x trimestres
    n = (~np.isnan(amostra)).sum(axis=1)
    soma = np.nansum(amostra, axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        rel = np.where(n >= 2, soma / n / med - 1, np.nan)
    ok = (n >= 2).any(axis=1)
    return np.nanmean(rel[ok], axis=1)


def p_bootstrap(boot: np.ndarray) -> float:
    """p-valor bilateral do bootstrap: fração das reamostras do outro lado do zero, vezes 2."""
    lado = min((boot <= 0).sum(), (boot >= 0).sum())
    return min(1.0, 2 * (lado + 1) / (len(boot) + 1))


def holm(p) -> np.ndarray:
    """Correção de Holm para comparações múltiplas (p-valores ajustados, mesma ordem da entrada)."""
    p = np.asarray(p, float)
    ajustado, maior = np.empty(len(p)), 0.0
    for i, j in enumerate(np.argsort(p, kind="stable")):
        maior = max(maior, min(1.0, (len(p) - i) * p[j]))
        ajustado[j] = maior
    return ajustado


linhas_c, linhas_c_ano, linhas_estab = [], [], []
for produto, nome in PRODUTOS.items():
    dp = bt[bt["produto"] == produto]
    for bairro, g in dp.groupby("bairro"):
        pct, reais = dif_bairro(g)
        boot = boot_bairro(g)
        lo, hi = np.percentile(boot, [2.5, 97.5])
        postos = g["cnpj"].nunique()
        trimestres_ok = int((g.groupby("trimestre")["cnpj"].size() >= 2).sum())
        if postos < MIN_POSTOS_BAIRRO:
            leitura = "poucos_postos"   # intervalo de 2 ou 3 postos reamostrados não é confiável
        else:
            leitura = "acima" if lo > 0 else ("abaixo" if hi < 0 else "nao_da_para_afirmar")
        linhas_c.append({"produto": produto, "bairro": codigo_bairro[bairro], "postos_no_periodo": postos,
                         "trimestres_com_2_postos": trimestres_ok, "diferenca_pct": pct,
                         "ic95_inf_pct": lo, "ic95_sup_pct": hi, "diferenca_reais": reais,
                         "leitura": leitura, "p_valor_bootstrap": p_bootstrap(boot)})
        for ano, ga in g.groupby(g["trimestre"].dt.year):
            v = dif_bairro(ga)[0]
            if not math.isnan(v):
                linhas_c_ano.append({"produto": produto, "bairro": codigo_bairro[bairro], "ano": ano,
                                     "diferenca_pct": v})
    tab = pd.DataFrame([l for l in linhas_c if l["produto"] == produto]).sort_values("diferenca_pct", ascending=False)
    guardar(f"c_bairros.{nome}.acima_da_mediana", int((tab["leitura"] == "acima").sum()))
    guardar(f"c_bairros.{nome}.abaixo_da_mediana", int((tab["leitura"] == "abaixo").sum()))
    guardar(f"c_bairros.{nome}.nao_da_para_afirmar", int((tab["leitura"] == "nao_da_para_afirmar").sum()))
    guardar(f"c_bairros.{nome}.poucos_postos", int((tab["leitura"] == "poucos_postos").sum()))
    guardar(f"c_bairros.{nome}.com_leitura", int((tab["leitura"] != "poucos_postos").sum()))
    postos_abaixo = tab.loc[tab["leitura"] == "abaixo", "postos_no_periodo"]
    if len(postos_abaixo):
        guardar(f"c_bairros.{nome}.abaixo_postos_min", int(postos_abaixo.min()))
        guardar(f"c_bairros.{nome}.abaixo_postos_max", int(postos_abaixo.max()))
    for pos, (_, r) in enumerate(tab.iterrows(), start=1):
        chave = f"c_bairros.{nome}.ranking.{pos:02d}"
        numeros.setdefault("c_bairros", {}).setdefault(nome, {}).setdefault("ranking", {})[f"{pos:02d}"] = {
            "bairro": r["bairro"], "leitura": r["leitura"], "postos": int(r["postos_no_periodo"])}
        guardar(f"{chave}.diferenca_pct", r["diferenca_pct"], "pct", 1)
        guardar(f"{chave}.ic95_inf_pct", r["ic95_inf_pct"], "pct", 1)
        guardar(f"{chave}.ic95_sup_pct", r["ic95_sup_pct"], "pct", 1)
        guardar(f"{chave}.diferenca_reais", r["diferenca_reais"], "reais", 2)

    # estabilidade do ranking: Spearman entre anos seguidos e entre os dois períodos
    anos = pd.DataFrame([l for l in linhas_c_ano if l["produto"] == produto])
    larga = anos.pivot(index="bairro", columns="ano", values="diferenca_pct")
    for a1, a2 in zip(larga.columns[:-1], larga.columns[1:]):
        par = larga[[a1, a2]].dropna()
        if len(par) < 5:
            continue
        rho, p, lo, hi = spearman_com_teste(par[a1], par[a2])
        linhas_estab.append({"produto": produto, "comparacao": f"{a1}x{a2}", "bairros": len(par),
                             "spearman": rho, "p_valor_permutacao": p, "ic95_inf": lo, "ic95_sup": hi})
    p1 = anos[anos["ano"] <= 2022].groupby("bairro")["diferenca_pct"].mean()
    p2 = anos[anos["ano"] >= 2023].groupby("bairro")["diferenca_pct"].mean()
    par = pd.concat([p1, p2], axis=1, keys=["p1", "p2"]).dropna()
    rho, p, lo, hi = spearman_com_teste(par["p1"], par["p2"])
    linhas_estab.append({"produto": produto, "comparacao": "2019a2022x2023a2026", "bairros": len(par),
                         "spearman": rho, "p_valor_permutacao": p, "ic95_inf": lo, "ic95_sup": hi})
    chave = f"c_bairros.{nome}.estabilidade_2019a2022_x_2023a2026"
    guardar(f"{chave}.bairros", len(par))
    guardar(f"{chave}.spearman", rho, "num", 2)
    guardar(f"{chave}.p_valor", p, "p", 3)
    guardar(f"{chave}.ic95_inf", lo, "num", 2)
    guardar(f"{chave}.ic95_sup", hi, "num", 2)
    consec = [l for l in linhas_estab if l["produto"] == produto and "x" in l["comparacao"]
              and not l["comparacao"].startswith("2019a")]
    guardar(f"c_bairros.{nome}.anos_seguidos.comparacoes", len(consec))
    guardar(f"c_bairros.{nome}.anos_seguidos.spearman_mediano",
            float(np.median([l["spearman"] for l in consec])), "num", 2)
    guardar(f"c_bairros.{nome}.anos_seguidos.com_p_abaixo_de_5pct",
            sum(l["p_valor_permutacao"] < 0.05 for l in consec))

# Holm sobre os p-valores dos bairros com leitura (4 postos ou mais), gasolina e etanol juntos
tab_c = pd.DataFrame(linhas_c)
com_leitura = tab_c["leitura"] != "poucos_postos"
tab_c["p_holm"] = np.nan
tab_c.loc[com_leitura, "p_holm"] = holm(tab_c.loc[com_leitura, "p_valor_bootstrap"])
tab_c["leitura_holm"] = np.where(~com_leitura, "poucos_postos", np.where(
    tab_c["p_holm"] >= 0.05, "nao_da_para_afirmar",
    np.where(tab_c["diferenca_pct"] > 0, "acima", "abaixo")))
guardar("c_bairros.holm.testes", int(com_leitura.sum()))
for produto, nome in PRODUTOS.items():
    t = tab_c[tab_c["produto"] == produto]
    guardar(f"c_bairros.holm.{nome}.acima", int((t["leitura_holm"] == "acima").sum()))
    guardar(f"c_bairros.holm.{nome}.abaixo", int((t["leitura_holm"] == "abaixo").sum()))
    guardar(f"c_bairros.holm.{nome}.menor_p_ajustado", float(t["p_holm"].min()), "p", 3)
tab_c.to_csv(SAIDA / "c_bairros.csv", index=False)
pd.DataFrame(linhas_c_ano).to_csv(SAIDA / "c_bairros_por_ano.csv", index=False)
pd.DataFrame(linhas_estab).to_csv(SAIDA / "c_bairros_estabilidade.csv", index=False)

# ================================================================= d) repasse
media = consulta(con, "05_media_semanal_cidade.sql")
media["semana_inicio"] = pd.to_datetime(media["semana_inicio"])
mudancas = consulta(con, "04_mudancas_de_preco.sql")
consecutivas = mudancas[mudancas["semanas_desde_anterior"] == 1]
for produto, nome in PRODUTOS.items():
    c = consecutivas[consecutivas["produto"] == produto]
    guardar(f"d_repasse.mudancas.{nome}.visitas_em_semanas_seguidas", len(c))
    guardar(f"d_repasse.mudancas.{nome}.pct_com_mudanca", c["mudou"].mean(), "pct", 0)
    guardar(f"d_repasse.mudancas.{nome}.variacao_mediana_quando_mudou",
            c.loc[c["mudou"], "variacao"].abs().median(), "reais", 2)

def indice_semanal(p: pd.DataFrame, tol=1e-9, max_iter=20000) -> pd.Series:
    """Nível de preço da cidade em cada semana, descontada a troca de postos na amostra.

    A ANP não visita os mesmos postos toda semana (em 2019, quase nenhum se repete de uma semana
    para a seguinte), então a média simples sobe ou desce quando entram postos mais caros ou mais
    baratos. Aqui preço = efeito do posto + efeito da semana (mínimos quadrados por médias
    alternadas); o efeito da semana é o nível da cidade para o mesmo conjunto fixo de postos.
    """
    y = p["preco"].to_numpy(float)
    gp, gs = codigos(p["cnpj"]), codigos(p["semana_inicio"])
    cp, cs = np.bincount(gp), np.bincount(gs)
    a, w = np.zeros(cp.size), np.zeros(cs.size)
    for _ in range(max_iter):
        w_novo = np.bincount(gs, y - a[gp], cs.size) / cs
        a = np.bincount(gp, y - w_novo[gs], cp.size) / cp
        if np.max(np.abs(w_novo - w)) < tol:
            w = w_novo
            break
        w = w_novo
    nivel = w + a[gp].mean()          # na escala do posto médio da amostra, em reais
    semanas = pd.Series(pd.factorize(p["semana_inicio"])[1])
    return pd.Series(nivel, index=pd.DatetimeIndex(semanas)).sort_index()


def agrupar_eventos(candidatos) -> list:
    """Altas seguidas viram um evento só: depois de um evento, ignora as próximas 4 semanas."""
    eventos, ultimo = [], None
    for s in candidatos:
        if ultimo is None or (s - ultimo).days > 7 * (JANELA_REPASSE + 1):
            eventos.append(s)
            ultimo = s
    return eventos


def mudanca_desde_antes(visitas: pd.DataFrame, s, k: int) -> pd.Series:
    """Postos visitados na semana s+k: preço nessa visita menos o da última visita entre s-4 e s-1."""
    depois = visitas[visitas["semana_inicio"] == s + pd.Timedelta(days=7 * k)].set_index("cnpj")["preco"]
    janela = visitas[(visitas["semana_inicio"] < s)
                     & (visitas["semana_inicio"] >= s - pd.Timedelta(days=7 * JANELA_ANTES))]
    antes = janela.sort_values("semana_inicio").groupby("cnpj")["preco"].last()
    return (depois - antes).dropna()


def ic_media(valores, b: int = B):
    v = np.asarray(valores, float)
    boot = v[rng.integers(0, len(v), (b, len(v)))].mean(axis=1)
    return np.percentile(boot, [2.5, 97.5])


linhas_d, linhas_ev, linhas_idx = [], [], []
for produto, nome in PRODUTOS.items():
    visitas = painel[painel["produto"] == produto]
    idx = indice_semanal(visitas)
    consecutiva = idx.index.to_series().diff() == pd.Timedelta(days=7)
    var = (idx / idx.shift(1) - 1).where(consecutiva)
    for s in idx.index:
        linhas_idx.append({"produto": produto, "semana_inicio": s.date(), "indice_reais": idx[s],
                           "variacao_pct": var[s]})
    candidatos = var[var >= LIMITE_ALTA].index
    eventos = agrupar_eventos(candidatos)

    # comparação com a média simples (sql/05): quantas "altas de 2%" ela acusaria
    m = media[media["produto"] == produto]
    simples = m[(m["variacao_pct"] >= LIMITE_ALTA) & (m["anterior_e_consecutiva"] == True)]  # noqa: E712
    guardar(f"d_repasse.{nome}.semanas_com_alta_media_simples", len(simples))
    # na mesma semana, quanto o índice chega a se afastar da média simples dos postos coletados
    distancia = (idx - m.set_index("semana_inicio")["media_cidade"]).abs()
    guardar(f"d_repasse.{nome}.maior_distancia_indice_media_simples", float(distancia.max()), "reais", 2)
    guardar(f"d_repasse.{nome}.semanas_com_alta_indice_ajustado", len(candidatos))
    guardar(f"d_repasse.{nome}.eventos", len(eventos))

    fracoes = {k: [] for k in range(JANELA_REPASSE + 1)}
    subiram = {k: [] for k in range(JANELA_REPASSE + 1)}
    for s in eventos:
        alta = idx[s] - idx[s - pd.Timedelta(days=7)]
        ev = {"produto": produto, "semana_da_alta": s.date(), "alta_pct": var[s], "alta_reais": alta}
        for k in range(JANELA_REPASSE + 1):
            dif = mudanca_desde_antes(visitas, s, k)
            ev[f"postos_semana_{k}"] = len(dif)
            if len(dif) < 5:
                continue
            fracoes[k].append(dif.mean() / alta)
            subiram[k].append((dif > 0).mean())
        linhas_ev.append(ev)
    for k in range(JANELA_REPASSE + 1):
        f, sb = np.array(fracoes[k]), np.array(subiram[k])
        lo, hi = ic_media(f)
        slo, shi = ic_media(sb)
        linhas_d.append({"produto": produto, "semanas_depois": k, "eventos_usados": len(f),
                         "fracao_media_repassada": f.mean(), "ic95_inf": lo, "ic95_sup": hi,
                         "pct_postos_que_subiram": sb.mean(), "pct_subiram_ic95_inf": slo,
                         "pct_subiram_ic95_sup": shi})
        chave = f"d_repasse.{nome}.semana_{k}"
        guardar(f"{chave}.eventos_usados", len(f))
        guardar(f"{chave}.fracao_media", f.mean(), "pct", 0)
        guardar(f"{chave}.ic95_inf", lo, "pct", 0)
        guardar(f"{chave}.ic95_sup", hi, "pct", 0)
        guardar(f"{chave}.pct_postos_que_subiram", sb.mean(), "pct", 0)
        guardar(f"{chave}.pct_subiram_ic95_inf", slo, "pct", 0)
        guardar(f"{chave}.pct_subiram_ic95_sup", shi, "pct", 0)

    # referência: semanas calmas (índice variou menos de 0,5%, sem alta nas 4 semanas antes).
    # Quantos postos estavam acima da própria visita anterior mesmo sem alta na cidade?
    calmas = []
    for s in var[(var.abs() < 0.005)].index:
        if any(0 <= (s - c).days <= 7 * JANELA_ANTES for c in candidatos):
            continue
        dif = mudanca_desde_antes(visitas, s, 0)
        if len(dif) >= 5:
            calmas.append((dif > 0).mean())
    lo, hi = ic_media(calmas)
    linhas_d.append({"produto": produto, "semanas_depois": "semana_calma", "eventos_usados": len(calmas),
                     "pct_postos_que_subiram": float(np.mean(calmas)), "pct_subiram_ic95_inf": lo,
                     "pct_subiram_ic95_sup": hi})
    chave = f"d_repasse.{nome}.semanas_calmas"
    guardar(f"{chave}.semanas", len(calmas))
    guardar(f"{chave}.pct_postos_que_subiram", float(np.mean(calmas)), "pct", 0)
    guardar(f"{chave}.ic95_inf", lo, "pct", 0)
    guardar(f"{chave}.ic95_sup", hi, "pct", 0)
pd.DataFrame(linhas_d).to_csv(SAIDA / "d_repasse.csv", index=False)
pd.DataFrame(linhas_ev).to_csv(SAIDA / "d_repasse_eventos.csv", index=False)
pd.DataFrame(linhas_idx).to_csv(SAIDA / "d_indice_semanal.csv", index=False)

# ================================================================= e) margem até ago/2020
margem = consulta(con, "08_margem_posto_mes.sql")
linhas_e = []
for (produto, nivel, grupo), g in pd.concat([
        margem.assign(nivel="tipo_bandeira", grupo=margem["tipo_bandeira"]),
        margem.assign(nivel="bandeira", grupo=margem["bandeira"]),
        margem.assign(nivel="todos", grupo="TODOS")]).groupby(["produto", "nivel", "grupo"]):
    q25, q50, q75 = np.percentile(g["margem"], [25, 50, 75])
    linhas_e.append({"produto": produto, "nivel": nivel, "grupo": grupo, "postos": g["cnpj"].nunique(),
                     "posto_meses": len(g), "margem_mediana": q50, "margem_p25": q25, "margem_p75": q75,
                     "margem_mediana_pct_da_compra": float(np.median(g["venda"] / g["compra"] - 1))})
    if nivel != "bandeira":   # por rede: só no CSV
        chave = f"e_margem.{PRODUTOS[produto]}.{grupo.lower()}"
        guardar(f"{chave}.postos", g["cnpj"].nunique())
        guardar(f"{chave}.mediana", q50, "reais", 2)
        guardar(f"{chave}.p25", q25, "reais", 2)
        guardar(f"{chave}.p75", q75, "reais", 2)
pd.DataFrame(linhas_e).to_csv(SAIDA / "e_margem.csv", index=False)
numeros["e_margem"]["periodo"] = {"valor": [str(margem["mes"].min())[:10], str(margem["mes"].max())[:10]],
                                  "texto": f"{pd.Timestamp(margem['mes'].min()):%m/%Y} a {pd.Timestamp(margem['mes'].max()):%m/%Y}"}

con.close()
(SAIDA / "numeros.json").write_text(json.dumps(numeros, ensure_ascii=False, indent=2), encoding="utf-8")
print("resultados gravados em", SAIDA)
