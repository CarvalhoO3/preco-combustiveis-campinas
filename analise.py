"""
Preço da gasolina comum e do etanol em Campinas e região, com dados abertos da ANP.

O que faz:
1. Baixa (se ainda não estiverem em dados/) os CSVs mensais da Série Histórica
   de Preços de Combustíveis da ANP, de dez/2024 a nov/2026.
2. Confere os dados, filtra as cidades da região e monta um banco SQLite em memória.
3. Roda as consultas da pasta sql/ e salva cada resultado em resultados/.
4. Gera os gráficos em graficos/.
5. Escreve resultados/numeros.json, resultados/conclusoes.md e painel.html.

Como rodar:  python -I analise.py
"""
import html
import json
import sqlite3
import unicodedata
from pathlib import Path
from string import Template

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import requests
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

PASTA = Path(__file__).resolve().parent
DADOS = PASTA / "dados"
SQL = PASTA / "sql"
GRAFICOS = PASTA / "graficos"
RESULTADOS = PASTA / "resultados"

# ---------- fonte: arquivos mensais de gasolina e etanol da ANP ----------
BASE = ("https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/"
        "arquivos/shpc/dsan")
# os nomes dos arquivos de 2026 não seguem um padrão único na página da ANP
ARQUIVOS = {"2024-12": f"{BASE}/2024/precos-gasolina-etanol-12.csv"}
for m in range(1, 13):
    ARQUIVOS[f"2025-{m:02d}"] = f"{BASE}/2025/precos-gasolina-etanol-{m:02d}.csv"
ARQUIVOS.update({
    "2026-01": f"{BASE}/2026/01-dados-abertos-precos-gasolina-etanol.csv",
    "2026-02": f"{BASE}/2026/02-cados-abertos-preco-gasolina-etanol.csv",
    "2026-03": f"{BASE}/2026/03-dados-abertos-precos-gasolina-etanol.csv",
    "2026-04": f"{BASE}/2026/04-dados-abertos-precos-gasolina-etanol",
    "2026-05": f"{BASE}/2026/05-dados-abertos-precos-gasolina-etanol.csv",
    "2026-06": f"{BASE}/2026/06-dados-abertos-precos-2026-06-gasolina-etanol.csv",
    "2026-07": f"{BASE}/2026/07-dados-abertos-precos-gasolina-etanol.csv",
    "2026-08": f"{BASE}/2026/08-dados-abertos-precos-2026-08-gasolina-etanol.csv",
    "2026-09": f"{BASE}/2026/09-dados-abertos-precos-2026-09-gasolina-etanol.csv",
    "2026-10": f"{BASE}/2026/10-gasolina-etanol.csv",
    "2026-11": f"{BASE}/2026/11-gasolina-etanol.csv",
})

# cidades pedidas (nome como aparece na base -> nome para exibir)
CIDADES = {
    "CAMPINAS": "Campinas", "AMPARO": "Amparo", "JUNDIAI": "Jundiaí",
    "VALINHOS": "Valinhos", "VINHEDO": "Vinhedo", "INDAIATUBA": "Indaiatuba",
    "SUMARE": "Sumaré", "HORTOLANDIA": "Hortolândia", "AMERICANA": "Americana",
    "PAULINIA": "Paulínia", "BRAGANCA PAULISTA": "Bragança Paulista",
}
PRODUTOS = ["GASOLINA", "ETANOL"]  # gasolina comum e etanol hidratado

# cores (validadas com o validador de paleta da skill dataviz)
AZUL = "#257de0"      # gasolina
LARANJA = "#f47230"   # etanol
AZUL_CLARO = "#9dc8f7"
CINZA = "#8a8a8a"
TEXTO = "#191919"
TEXTO_2 = "#666666"
GRADE = "#e6e6e6"
MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()

plt.rcParams.update({
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#b0b0b0",
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.titlepad": 12,
    "text.color": TEXTO,
    "axes.labelcolor": TEXTO_2,
    "xtick.color": TEXTO_2,
    "ytick.color": TEXTO_2,
    "text.parse_math": False,  # "R$ ... R$" no mesmo texto não vira fórmula
})


# ---------- formatação no padrão brasileiro ----------

def br(valor: float, casas: int = 1) -> str:
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def reais(valor: float, casas: int = 2) -> str:
    return "R$ " + br(valor, casas)


def cerca(valor: float) -> str:
    """Valor de tanque arredondado para reais inteiros."""
    return "cerca de R$ " + br(round(valor), 0)


def rotulo_mes(mes: str) -> str:
    ano, numero = mes.split("-")
    return f"{MESES[int(numero) - 1]}/{ano[2:]}"


def sem_acento(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in texto if not unicodedata.combining(c))


# prefixos abreviados que aparecem nos nomes de bairro
ABREVIACOES = {"JD": "JARDIM", "JDM": "JARDIM", "PQ": "PARQUE", "PRQ": "PARQUE",
               "VL": "VILA", "RES": "RESIDENCIAL", "CH": "CHACARA", "CJ": "CONJUNTO",
               "DIST": "DISTRITO", "NUC": "NUCLEO"}


def padronizar_bairro(bairro) -> str:
    """Abrevia por extenso e deixa em maiúsculas, mantendo os acentos."""
    if not isinstance(bairro, str) or not bairro.strip():
        return "NÃO INFORMADO"
    texto = bairro.upper().replace(".", ". ")
    palavras = [p.strip(".,") for p in texto.split()]
    palavras = [ABREVIACOES.get(sem_acento(p), p) for p in palavras if p]
    return " ".join(palavras)


def nomes_de_bairro(cidades: pd.Series, bairros: pd.Series) -> pd.Series:
    """Agrupa grafias que só mudam no acento e devolve um nome único para exibir.
    A chave de agrupamento é o nome sem acento; o nome exibido é a grafia
    acentuada mais comum (ou a mais comum, se nenhuma tiver acento)."""
    nomes = bairros.map(padronizar_bairro)
    tabela = pd.DataFrame({"cidade": cidades.values, "nome": nomes.values})
    tabela["chave"] = tabela["nome"].map(sem_acento)
    tabela["acento"] = tabela["nome"] != tabela["chave"]
    contagem = (tabela.groupby(["cidade", "chave", "nome", "acento"]).size()
                .reset_index(name="n")
                .sort_values(["acento", "n"], ascending=False)
                .drop_duplicates(["cidade", "chave"]))
    escolhido = contagem.set_index(["cidade", "chave"])["nome"]
    indice = pd.MultiIndex.from_arrays([tabela["cidade"], tabela["chave"]])
    nomes = pd.Series(escolhido.reindex(indice).values, index=bairros.index)
    return nomes.map(lambda n: ACENTOS.get(n, n))


# bairros que a base só traz sem acento (correção apenas no nome exibido)
ACENTOS = {"ANHANGABAU": "ANHANGABAÚ", "CAMBUI": "CAMBUÍ"}


def nome_bairro(bairro: str) -> str:
    minusculas = {"DA", "DE", "DO", "DAS", "DOS", "E"}
    return " ".join(p.lower() if p in minusculas else p.capitalize() for p in bairro.split())


# ---------- 1. dados ----------

def baixar_dados() -> None:
    DADOS.mkdir(exist_ok=True)
    for mes, url in ARQUIVOS.items():
        destino = DADOS / f"gasolina-etanol-{mes}.csv"
        if destino.exists():
            continue
        print(f"Baixando {mes}...")
        resposta = requests.get(url, timeout=120, headers={"User-Agent": "Mozilla/5.0"})
        resposta.raise_for_status()
        destino.write_bytes(resposta.content)


def carregar_banco() -> tuple[sqlite3.Connection, dict]:
    partes = []
    print("Conferência dos dados")
    for mes in ARQUIVOS:
        df = pd.read_csv(DADOS / f"gasolina-etanol-{mes}.csv", sep=";", dtype=str,
                         encoding="utf-8-sig")
        datas = pd.to_datetime(df["Data da Coleta"], format="%d/%m/%Y", errors="coerce")
        fora = int((datas.dt.strftime("%Y-%m") != mes).sum())
        print(f"  {mes}: {len(df):,} linhas no Brasil".replace(",", ".")
              + (f", {fora} datas fora do mês" if fora else ""))
        partes.append(df)
    brasil = pd.concat(partes, ignore_index=True)

    sp = brasil[brasil["Estado - Sigla"].str.strip() == "SP"].copy()
    sp["Municipio"] = sp["Municipio"].str.strip().str.upper()
    ausentes = [CIDADES[c] for c in CIDADES if c not in set(sp["Municipio"])]
    regiao = sp[sp["Municipio"].isin(CIDADES) & sp["Produto"].isin(PRODUTOS)].copy()

    regiao["preco"] = pd.to_numeric(regiao["Valor de Venda"].str.replace(",", "."),
                                    errors="coerce")
    regiao["data"] = pd.to_datetime(regiao["Data da Coleta"], format="%d/%m/%Y",
                                    errors="coerce")
    vazios = int(regiao[["preco", "data", "CNPJ da Revenda"]].isna().sum().sum())
    repetidas = int(regiao.duplicated(["CNPJ da Revenda", "Produto", "data"]).sum())
    regiao = regiao.dropna(subset=["preco", "data", "CNPJ da Revenda"])
    regiao = regiao.drop_duplicates(["CNPJ da Revenda", "Produto", "data"])

    # o posto vira um número: o CNPJ não sai do script
    codigos = {cnpj: i for i, cnpj in enumerate(sorted(regiao["CNPJ da Revenda"].unique()), 1)}
    coletas = pd.DataFrame({
        "cidade": regiao["Municipio"].map(CIDADES),
        "posto": regiao["CNPJ da Revenda"].map(codigos),
        "bairro": nomes_de_bairro(regiao["Municipio"], regiao["Bairro"]),
        "produto": regiao["Produto"],
        "data": regiao["data"].dt.strftime("%Y-%m-%d"),
        "mes": regiao["data"].dt.strftime("%Y-%m"),
        "preco": regiao["preco"],
        "bandeira": regiao["Bandeira"].str.strip().str.upper(),
    })

    print(f"  Brasil: {len(brasil):,} linhas; SP: {len(sp):,}".replace(",", "."))
    print(f"  Região (gasolina comum e etanol): {len(coletas):,} coletas, "
          f"{coletas['posto'].nunique()} postos, {coletas['cidade'].nunique()} cidades"
          .replace(",", "."))
    print(f"  Campos vazios: {vazios}; coletas repetidas: {repetidas}")
    print(f"  Cidades pedidas que não aparecem na base: {', '.join(ausentes) or 'nenhuma'}")
    for produto, g in coletas.groupby("produto"):
        print(f"  {produto}: de {reais(g['preco'].min())} a {reais(g['preco'].max())}, "
              f"mediana {reais(g['preco'].median())}")

    con = sqlite3.connect(":memory:")
    coletas.to_sql("coletas", con, index=False)
    info = {
        "coletas": len(coletas),
        "postos": int(coletas["posto"].nunique()),
        "cidades_ausentes": ausentes,
        "bairros": int(coletas[["cidade", "bairro"]].drop_duplicates().shape[0]),
    }
    return con, info


def rodar_consultas(con: sqlite3.Connection) -> dict:
    RESULTADOS.mkdir(exist_ok=True)
    resultados = {}
    for arquivo in sorted(SQL.glob("*.sql")):
        df = pd.read_sql_query(arquivo.read_text(encoding="utf-8"), con)
        df.to_csv(RESULTADOS / f"{arquivo.stem}.csv", index=False, encoding="utf-8-sig")
        resultados[arquivo.stem] = df
        print(f"\n{arquivo.name}: {len(df)} linhas\n{df.head(12).to_string(index=False)}")
    return resultados


# ---------- 2. gráficos ----------

def salvar(fig, nome: str) -> None:
    fig.tight_layout()
    fig.savefig(GRAFICOS / nome, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def limpar_eixo_x(ax) -> None:
    ax.xaxis.set_visible(False)
    ax.spines["bottom"].set_visible(False)


def grafico_ranking(df: pd.DataFrame, periodo: str) -> None:
    df = df.sort_values("gasolina", ascending=False).reset_index(drop=True)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 5.2), sharey=True)
    y = range(len(df))
    for ax, coluna, cor, nome in [(ax1, "gasolina", AZUL, "Gasolina comum"),
                                  (ax2, "etanol", LARANJA, "Etanol")]:
        menor = df[coluna].min()
        # pontos em vez de barras: o eixo não começa no zero, e barra cortada engana
        ax.hlines(y, df[coluna].min() - 0.2, df[coluna], color=GRADE, linewidth=1.5, zorder=1)
        ax.scatter(df[coluna], y, color=cor, s=[110 if v == menor else 55 for v in df[coluna]],
                   edgecolor="white", linewidth=2, zorder=2)
        for i, v in enumerate(df[coluna]):
            ax.text(v + 0.025, i, reais(v), va="center", fontsize=10,
                    fontweight="bold" if v == menor else "normal")
        ax.set_xlim(df[coluna].min() - 0.2, df[coluna].max() + 0.25)
        ax.xaxis.set_major_formatter(lambda v, _: reais(v))
        ax.tick_params(axis="x", labelsize=9)
        ax.set_title(f"{nome} (R$ por litro)", fontsize=12)
    ax1.set_yticks(list(y))
    ax1.set_yticklabels(df["cidade"])
    fig.suptitle(f"Preço médio por cidade, {periodo}", x=0.01, ha="left",
                 fontsize=14, fontweight="bold")
    fig.text(0.01, -0.02, "Ponto maior e valor em negrito = cidade mais barata. Média dos postos "
             "de cada cidade.", fontsize=9, color=TEXTO_2)
    salvar(fig, "ranking_cidades.png")


def grafico_mensal(df: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(11, 4.4))
    x = list(range(len(df)))
    for coluna, cor, nome in [("gasolina", AZUL, "Gasolina comum"), ("etanol", LARANJA, "Etanol")]:
        ax.plot(x, df[coluna], color=cor, linewidth=2, marker="o", markersize=4)
        ax.annotate(f"{nome}\n{reais(df[coluna].iloc[-1])}", xy=(x[-1], df[coluna].iloc[-1]),
                    xytext=(8, 0), textcoords="offset points", va="center", fontsize=10)
    ax.set_xticks(x[::2])
    ax.set_xticklabels([rotulo_mes(m) for m in df["mes"]][::2])
    ax.set_xlim(-0.5, len(df) + 2.5)
    ax.set_ylim(0, df["gasolina"].max() * 1.15)
    ax.yaxis.set_major_formatter(lambda v, _: reais(v))
    ax.grid(axis="y", color=GRADE)
    ax.set_axisbelow(True)
    ax.set_title("Preço médio do litro na região, mês a mês")
    salvar(fig, "preco_mensal.png")


def grafico_etanol(df: pd.DataFrame, ordem: list) -> None:
    tabela = df.pivot(index="cidade", columns="mes", values="etanol_pct_gasolina").loc[ordem]
    desvio = max(abs(tabela.min().min() - 70), abs(tabela.max().max() - 70))
    norma = TwoSlopeNorm(vmin=70 - desvio, vcenter=70, vmax=70 + desvio)
    mapa = LinearSegmentedColormap.from_list("etanol_gasolina", [LARANJA, "#efefef", AZUL])
    fig, ax = plt.subplots(figsize=(13, 5.2))
    ax.imshow(tabela.values, cmap=mapa, norm=norma, aspect="auto")
    for i in range(tabela.shape[0]):
        for j in range(tabela.shape[1]):
            v = tabela.values[i, j]
            if pd.isna(v):
                ax.text(j, i, "sem\ndado", ha="center", va="center", fontsize=6.5, color=TEXTO_2)
                continue
            ax.text(j, i, br(v), ha="center", va="center", fontsize=7.5,
                    fontweight="bold" if v <= 70 else "normal")
    ax.set_xticks(range(tabela.shape[1]))
    ax.set_xticklabels([rotulo_mes(m) for m in tabela.columns], rotation=90, fontsize=9)
    ax.set_yticks(range(tabela.shape[0]))
    ax.set_yticklabels(tabela.index)
    ax.set_xticks([j - 0.5 for j in range(1, tabela.shape[1])], minor=True)
    ax.set_yticks([i - 0.5 for i in range(1, tabela.shape[0])], minor=True)
    ax.grid(which="minor", color="white", linewidth=2)
    ax.tick_params(which="minor", length=0)
    for lado in ax.spines.values():
        lado.set_visible(False)
    ax.set_title("Etanol como % do preço da gasolina (até 70% = etanol compensa)")
    fig.text(0.01, -0.01, "Laranja: etanol compensou (70% ou menos, número em negrito). "
             "Azul: gasolina compensou. Cinza: empate perto de 70%.", fontsize=9, color=TEXTO_2)
    salvar(fig, "etanol_compensa.png")


def grafico_diferenca(df: pd.DataFrame) -> None:
    df = df[df["produto"] == "GASOLINA"].sort_values("diferenca").reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(10, 5.2))
    for i, linha in df.iterrows():
        ax.plot([linha["posto_mais_barato"], linha["posto_mais_caro"]], [i, i],
                color=AZUL_CLARO, linewidth=3, solid_capstyle="round", zorder=1)
        ax.scatter([linha["posto_mais_barato"]], [i], color=AZUL, s=60, zorder=2,
                   edgecolor="white", linewidth=2)
        ax.scatter([linha["posto_mais_caro"]], [i], color="#0e3d7e", s=60, zorder=2,
                   edgecolor="white", linewidth=2)
        ax.text(linha["posto_mais_caro"] + 0.04, i,
                f"{reais(linha['diferenca'])} por litro ({cerca(linha['economia_tanque_50l'])} "
                f"em 50 L)", va="center", fontsize=9.5)
    ax.set_yticks(range(len(df)))
    ax.set_yticklabels(df["cidade"])
    ax.set_xlim(df["posto_mais_barato"].min() - 0.1, df["posto_mais_caro"].max() + 0.85)
    ax.xaxis.set_major_formatter(lambda v, _: reais(v))
    ax.grid(axis="x", color=GRADE)
    ax.set_axisbelow(True)
    ax.set_title("Gasolina comum: posto mais barato x mais caro da mesma cidade")
    fig.text(0.01, -0.01, "Ponto claro: média do posto mais barato. Ponto escuro: do mais caro. "
             "Últimos 12 meses, postos com 3 coletas ou mais.", fontsize=9, color=TEXTO_2)
    salvar(fig, "diferenca_na_cidade.png")


def grafico_bairros(df: pd.DataFrame, media_regiao: float) -> None:
    top = df.iloc[::-1].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(10, 0.42 * len(top) + 1.6))
    nomes = [f"{nome_bairro(b)} ({c})" for b, c in zip(top["bairro"], top["cidade"])]
    y = range(len(top))
    # linha do preço do bairro até a média da região: o tamanho é a distância da média
    ax.hlines(y, top["gasolina"], media_regiao, color=AZUL_CLARO, linewidth=3, zorder=1)
    ax.scatter(top["gasolina"], y, color=AZUL, s=60, edgecolor="white", linewidth=2, zorder=2)
    direita = max(media_regiao, top["gasolina"].max())
    for i, (v, n) in enumerate(zip(top["gasolina"], top["postos"])):
        lado = "abaixo" if v < media_regiao else "acima"
        ax.text(min(v, media_regiao) - 0.02, i, reais(v), va="center", ha="right", fontsize=10)
        ax.text(direita + 0.03, i, f"{reais(abs(media_regiao - v))} {lado} ({n} postos)",
                va="center", fontsize=9, color=TEXTO_2)
    ax.axvline(media_regiao, color=CINZA, linestyle="--", linewidth=1.2)
    ax.text(media_regiao, len(top) - 0.3, f"média da região {reais(media_regiao)}",
            color=TEXTO_2, fontsize=9.5, va="bottom", ha="center")
    ax.set_yticks(list(y))
    ax.set_yticklabels(nomes)
    ax.set_xlim(top["gasolina"].min() - 0.2, direita + 0.45)
    ax.set_ylim(-0.6, len(top) + 0.2)
    limpar_eixo_x(ax)
    ax.set_title("Gasolina comum nos bairros com 3 postos ou mais pesquisados")
    salvar(fig, "bairros.png")


# ---------- 3. números e conclusões ----------

def calcular_numeros(r: dict, info: dict) -> tuple[dict, list, dict]:
    men = r["01_preco_mensal_regiao"]
    cid = r["02_ranking_cidades"]
    eta = r["03_etanol_compensa"]
    dif = r["04_diferenca_na_cidade"]
    bai = r["05_bairros"]
    var = r["06_variacao_periodo"]
    ban = r["07_bandeira"]

    ultimos12 = men.tail(12)
    periodo12 = f"{rotulo_mes(ultimos12['mes'].iloc[0])} a {rotulo_mes(ultimos12['mes'].iloc[-1])}"
    gas_barata, gas_cara = cid.iloc[0], cid.iloc[-1]
    eta_ord = cid.sort_values("etanol")
    eta_barata = eta_ord.iloc[0]

    compensou = men[men["etanol_pct_gasolina"] <= 70]
    menor_pct = men.loc[men["etanol_pct_gasolina"].idxmin()]
    maior_pct = men.loc[men["etanol_pct_gasolina"].idxmax()]
    por_cidade = eta.groupby("cidade")["etanol_compensou"].agg(["sum", "count"])
    por_cidade = por_cidade.sort_values("sum", ascending=False)
    cidade_mais_etanol = por_cidade.index[0]

    gas_dif = dif[dif["produto"] == "GASOLINA"].sort_values("diferenca", ascending=False)
    maior_dif = gas_dif.iloc[0]
    campinas_dif = gas_dif[gas_dif["cidade"] == "Campinas"].iloc[0]

    gas_var = men["gasolina"].iloc[-1] / men["gasolina"].iloc[0] - 1
    eta_var = men["etanol"].iloc[-1] / men["etanol"].iloc[0] - 1
    var_gas = var[var["produto"] == "GASOLINA"].sort_values("variacao_pct")
    mes_gas_min = men.loc[men["gasolina"].idxmin()]
    mes_gas_max = men.loc[men["gasolina"].idxmax()]

    media_regiao_gas = bai["gasolina"].iloc[0] - bai["diferenca_media_regiao"].iloc[0]
    branca = ban[ban["grupo"] == "BRANCA"].iloc[0]
    bandeiradas = ban[ban["grupo"].isin(["IPIRANGA", "RAIZEN", "VIBRA"])]
    media_bandeiradas = (bandeiradas["gasolina"] * bandeiradas["postos"]).sum() / bandeiradas["postos"].sum()

    t = {
        "periodo": f"{rotulo_mes(men['mes'].iloc[0])} a {rotulo_mes(men['mes'].iloc[-1])}",
        "meses": str(len(men)),
        "periodo12": periodo12,
        "coletas": br(info["coletas"], 0),
        "postos": br(info["postos"], 0),
        "cidades": str(cid.shape[0]),
        "cidades_ausentes": ", ".join(info["cidades_ausentes"]) or "nenhuma",
        "gas_cidade_barata": gas_barata["cidade"],
        "gas_cidade_barata_valor": reais(gas_barata["gasolina"]),
        "gas_cidade_cara": gas_cara["cidade"],
        "gas_cidade_cara_valor": reais(gas_cara["gasolina"]),
        "gas_cidades_dif": reais(gas_cara["gasolina"] - gas_barata["gasolina"]),
        "gas_cidades_tanque": cerca(50 * (gas_cara["gasolina"] - gas_barata["gasolina"])),
        "eta_cidade_barata": eta_barata["cidade"],
        "eta_cidade_barata_valor": reais(eta_barata["etanol"]),
        "eta_cidade_cara": eta_ord.iloc[-1]["cidade"],
        "eta_cidade_cara_valor": reais(eta_ord.iloc[-1]["etanol"]),
        "meses_etanol": str(len(compensou)),
        "meses_sem_etanol_lista": " e ".join(
            rotulo_mes(m) for m in men.loc[men["etanol_pct_gasolina"] > 70, "mes"]) or "nenhum",
        "celulas_etanol": f"{int(eta['etanol_compensou'].sum())} de {len(eta)}",
        "menor_pct": br(menor_pct["etanol_pct_gasolina"]),
        "menor_pct_mes": rotulo_mes(menor_pct["mes"]),
        "maior_pct": br(maior_pct["etanol_pct_gasolina"]),
        "maior_pct_mes": rotulo_mes(maior_pct["mes"]),
        "pct_medio_12m": br(100 * ultimos12["etanol"].mean() / ultimos12["gasolina"].mean()),
        "cidade_mais_etanol": cidade_mais_etanol,
        "cidade_mais_etanol_meses": str(int(por_cidade.iloc[0]["sum"])),
        "cidades_sem_etanol": str(int((por_cidade["sum"] == 0).sum())),
        "dif_cidade": maior_dif["cidade"],
        "dif_valor": reais(maior_dif["diferenca"]),
        "dif_pct": br(maior_dif["diferenca_pct"]),
        "dif_tanque": cerca(maior_dif["economia_tanque_50l"]),
        "dif_postos": str(int(maior_dif["postos"])),
        "dif_2_cidade": gas_dif.iloc[1]["cidade"],
        "dif_2_valor": reais(gas_dif.iloc[1]["diferenca"]),
        "dif_2_tanque": cerca(gas_dif.iloc[1]["economia_tanque_50l"]),
        "dif_campinas": reais(campinas_dif["diferenca"]),
        "dif_campinas_tanque": cerca(campinas_dif["economia_tanque_50l"]),
        "dif_campinas_postos": str(int(campinas_dif["postos"])),
        "bairro_1": nome_bairro(bai.iloc[0]["bairro"]),
        "bairro_1_cidade": bai.iloc[0]["cidade"],
        "bairro_1_valor": reais(bai.iloc[0]["gasolina"]),
        "bairro_1_abaixo": reais(-bai.iloc[0]["diferenca_media_regiao"]),
        "bairros_avaliados": str(len(bai)),
        "top10_bairros_cidades": str(bai.head(10)["cidade"].nunique()),
        "media_regiao_gas": reais(media_regiao_gas),
        "gas_inicio": reais(men["gasolina"].iloc[0]),
        "gas_fim": reais(men["gasolina"].iloc[-1]),
        "gas_var": br(100 * abs(gas_var)),
        "gas_var_sentido": "subiu" if gas_var >= 0 else "caiu",
        "eta_inicio": reais(men["etanol"].iloc[0]),
        "eta_fim": reais(men["etanol"].iloc[-1]),
        "eta_var": br(100 * abs(eta_var)),
        "eta_var_sentido": "subiu" if eta_var >= 0 else "caiu",
        "gas_mes_min": rotulo_mes(mes_gas_min["mes"]),
        "gas_mes_min_valor": reais(mes_gas_min["gasolina"]),
        "gas_mes_max": rotulo_mes(mes_gas_max["mes"]),
        "gas_mes_max_valor": reais(mes_gas_max["gasolina"]),
        "var_gas_menor_cidade": var_gas.iloc[0]["cidade"],
        "var_gas_menor": br(var_gas.iloc[0]["variacao_pct"]),
        "var_gas_maior_cidade": var_gas.iloc[-1]["cidade"],
        "var_gas_maior": br(var_gas.iloc[-1]["variacao_pct"]),
        "branca_gas": reais(branca["gasolina"]),
        "branca_postos": str(int(branca["postos"])),
        "bandeiradas_gas": reais(media_bandeiradas),
        "branca_dif": reais(media_bandeiradas - branca["gasolina"]),
    }

    if len(compensou) == 0:
        frase_etanol = (f"na média da região, o etanol não ficou abaixo de 70% da gasolina em "
                        f"nenhum dos {t['meses']} meses (o mais perto foi {t['menor_pct']}% em "
                        f"{t['menor_pct_mes']}).")
    else:
        frase_etanol = (f"na média da região, o etanol ficou em 70% ou menos do preço da gasolina "
                        f"em {t['meses_etanol']} dos {t['meses']} meses (ficaram de fora: "
                        f"{t['meses_sem_etanol_lista']}). "
                        f"O melhor mês foi {t['menor_pct_mes']} ({t['menor_pct']}%) e o pior, "
                        f"{t['maior_pct_mes']} ({t['maior_pct']}%).")
    if t["dif_cidade"] == "Campinas":
        frase_campinas = (f"Em seguida vem {t['dif_2_cidade']}, com {t['dif_2_valor']} por litro "
                          f"({t['dif_2_tanque']} em 50 litros).")
    else:
        frase_campinas = (f"Em Campinas, entre {t['dif_campinas_postos']} postos, a diferença foi de "
                          f"{t['dif_campinas']} por litro ({t['dif_campinas_tanque']} em 50 litros).")
    conclusoes = [
        f"Cidade mais barata: nos últimos 12 meses ({t['periodo12']}), {t['gas_cidade_barata']} "
        f"teve a gasolina comum mais barata, {t['gas_cidade_barata_valor']} o litro em média, e "
        f"{t['gas_cidade_cara']} a mais cara, {t['gas_cidade_cara_valor']} ({t['gas_cidades_dif']} "
        f"a mais por litro, {t['gas_cidades_tanque']} num tanque de 50 litros). No etanol, a mais "
        f"barata foi {t['eta_cidade_barata']} ({t['eta_cidade_barata_valor']}).",
        f"A diferença entre postos da mesma cidade foi bem maior que entre as médias das "
        f"cidades: em {t['dif_cidade']}, entre "
        f"{t['dif_postos']} postos, a média do mais caro ficou {t['dif_valor']} acima da do mais "
        f"barato ({t['dif_pct']}%, ou {t['dif_tanque']} em 50 litros), contra {t['gas_cidades_dif']} "
        f"entre a cidade mais barata e a mais cara. {frase_campinas}",
        f"Etanol x gasolina: {frase_etanol} Olhando cada cidade mês a mês, o etanol compensou em "
        f"{t['celulas_etanol']} combinações de cidade e mês.",
        f"Bairros: entre {t['bairros_avaliados']} bairros com 3 postos ou mais pesquisados, a "
        f"gasolina mais barata foi em {t['bairro_1']} ({t['bairro_1_cidade']}), "
        f"{t['bairro_1_valor']} o litro, {t['bairro_1_abaixo']} abaixo da média da região "
        f"({t['media_regiao_gas']}).",
        f"Variação no período: de {rotulo_mes(men['mes'].iloc[0])} a "
        f"{rotulo_mes(men['mes'].iloc[-1])}, a gasolina comum {t['gas_var_sentido']} "
        f"{t['gas_var']}% na região ({t['gas_inicio']} para {t['gas_fim']}) e o etanol "
        f"{t['eta_var_sentido']} {t['eta_var']}% ({t['eta_inicio']} para {t['eta_fim']}). "
        f"O mês mais barato da gasolina foi {t['gas_mes_min']} ({t['gas_mes_min_valor']}) e o "
        f"mais caro, {t['gas_mes_max']} ({t['gas_mes_max_valor']}).",
        f"Bandeira: os {t['branca_postos']} postos de bandeira branca (sem distribuidora "
        f"exclusiva) cobraram em média {t['branca_gas']} pela gasolina comum, {t['branca_dif']} "
        f"a menos que a média dos postos Ipiranga, Raízen (Shell) e Vibra (BR), "
        f"{t['bandeiradas_gas']}.",
    ]
    tabela = cid[["cidade", "postos", "gasolina", "etanol", "etanol_pct_gasolina"]]
    return t, conclusoes, tabela


# ---------- 4. painel ----------

PAINEL = Template("""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Onde abastecer mais barato em Campinas e região | dados ANP</title>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; background: #f2f4f7; color: #191919;
         font-family: "Segoe UI", Roboto, Arial, sans-serif; line-height: 1.45; }
  .pagina { max-width: 1200px; margin: 0 auto; padding: 36px 40px 28px; background: #fff; }
  header { border-bottom: 3px solid #257de0; padding-bottom: 16px; margin-bottom: 24px; }
  .rotulo { font-size: 13px; letter-spacing: .08em; text-transform: uppercase; color: #666; }
  h1 { margin: 6px 0; font-size: 30px; line-height: 1.2; }
  h2 { font-size: 18px; margin: 30px 0 10px; }
  .sub { margin: 0; color: #4a4a4a; font-size: 16px; }
  .kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 24px; }
  .kpi { background: #f6f8fb; border-left: 4px solid #257de0; padding: 14px 16px; border-radius: 4px; }
  .kpi.etanol { border-left-color: #f47230; }
  .kpi .valor { font-size: 25px; font-weight: 700; }
  .kpi .nome { font-size: 13.5px; color: #555; margin-top: 4px; }
  .achados { background: #fbfcfd; border: 1px solid #e3e7ec; border-radius: 6px; padding: 12px 22px; }
  .achados li { margin: 8px 0; font-size: 15px; }
  .grade { display: grid; grid-template-columns: 1fr 1fr; gap: 22px; }
  .grade .largo { grid-column: 1 / 3; }
  figure { margin: 0; }
  figure img { width: 100%; height: auto; border: 1px solid #edf0f3; border-radius: 6px; }
  .tabela { overflow-x: auto; }
  table { border-collapse: collapse; width: 100%; font-size: 14.5px; }
  th, td { padding: 8px 10px; border-bottom: 1px solid #e6e6e6; text-align: right; white-space: nowrap; }
  th:first-child, td:first-child, th:nth-child(2), td:nth-child(2) { text-align: left; }
  th { background: #f6f8fb; font-weight: 600; color: #333; }
  tr.destaque td { font-weight: 700; }
  .nota { font-size: 13px; color: #555; margin: 8px 0 0; }
  footer { margin-top: 28px; padding-top: 14px; border-top: 1px solid #e3e7ec;
           font-size: 12.5px; color: #555; display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
  a { color: #1b64be; }
  @media (max-width: 800px) {
    .pagina { padding: 22px 16px; }
    h1 { font-size: 23px; }
    .kpis { grid-template-columns: 1fr 1fr; }
    .kpi .valor { font-size: 21px; }
    .grade { grid-template-columns: 1fr; }
    .grade .largo { grid-column: auto; }
  }
</style>
</head>
<body>
<div class="pagina">
  <header>
    <div class="rotulo">Projeto de análise de dados</div>
    <h1>Onde abastecer mais barato em Campinas e região</h1>
    <p class="sub">$coletas preços de gasolina comum e etanol coletados pela ANP em $postos postos de $cidades cidades, $periodo</p>
  </header>

  <section class="kpis">
    <div class="kpi"><div class="valor">$gas_cidade_barata</div><div class="nome">Gasolina mais barata nos últimos 12 meses ($gas_cidade_barata_valor/L)</div></div>
    <div class="kpi etanol"><div class="valor">$eta_cidade_barata</div><div class="nome">Etanol mais barato nos últimos 12 meses ($eta_cidade_barata_valor/L)</div></div>
    <div class="kpi"><div class="valor">$dif_tanque</div><div class="nome">Diferença num tanque de 50 L entre o posto mais caro e o mais barato de $dif_cidade</div></div>
    <div class="kpi etanol"><div class="valor">$meses_etanol de $meses</div><div class="nome">Meses em que o etanol custou até 70% da gasolina (média da região)</div></div>
  </section>

  <section class="achados">
    <h2 style="margin-top:6px">O que os dados mostram</h2>
    <ul>
      $achados
    </ul>
  </section>

  <h2>Ranking das cidades ($periodo12)</h2>
  <div class="tabela">
    <table>
      <thead><tr><th>#</th><th>Cidade</th><th>Postos</th><th>Gasolina (R$$/L)</th><th>Etanol (R$$/L)</th><th>Etanol / gasolina</th></tr></thead>
      <tbody>
        $linhas_tabela
      </tbody>
    </table>
  </div>
  <p class="nota">Ordenado pela gasolina comum. Abaixo de 70%, o etanol tende a compensar (a regra é aproximada e muda de carro para carro).</p>

  <h2>Gráficos</h2>
  <section class="grade">
    <figure class="largo"><img src="graficos/ranking_cidades.png" alt="Preço médio da gasolina comum e do etanol por cidade nos últimos 12 meses"></figure>
    <figure class="largo"><img src="graficos/preco_mensal.png" alt="Preço médio mensal da gasolina comum e do etanol na região"></figure>
    <figure class="largo"><img src="graficos/etanol_compensa.png" alt="Etanol como porcentagem do preço da gasolina, por cidade e mês"></figure>
    <figure><img src="graficos/diferenca_na_cidade.png" alt="Diferença entre o posto mais barato e o mais caro de cada cidade"></figure>
    <figure><img src="graficos/bairros.png" alt="Preço médio da gasolina comum nos bairros com 3 postos ou mais pesquisados"></figure>
  </section>

  <footer>
    <span>Fonte: <a href="https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/serie-historica-de-precos-de-combustiveis">Série Histórica de Preços de Combustíveis, ANP</a>. Análise de dados históricos; preços de hoje podem ser outros.</span>
    <span>Luan Carvalho · SQL (SQLite) · Python (pandas, matplotlib)</span>
  </footer>
</div>
</body>
</html>
""")


def gerar_painel(t: dict, conclusoes: list, tabela: pd.DataFrame) -> None:
    valores = {chave: html.escape(str(valor)) for chave, valor in t.items()}
    valores["achados"] = "\n      ".join(f"<li>{html.escape(c)}</li>" for c in conclusoes)
    linhas = []
    for i, linha in enumerate(tabela.itertuples(index=False), start=1):
        classe = ' class="destaque"' if i == 1 else ""
        linhas.append(
            f"<tr{classe}><td>{i}</td><td>{html.escape(linha.cidade)}</td><td>{linha.postos}</td>"
            f"<td>{br(linha.gasolina, 2)}</td><td>{br(linha.etanol, 2)}</td>"
            f"<td>{br(linha.etanol_pct_gasolina)}%</td></tr>")
    valores["linhas_tabela"] = "\n        ".join(linhas)
    (PASTA / "painel.html").write_text(PAINEL.substitute(valores), encoding="utf-8")


def main() -> None:
    GRAFICOS.mkdir(exist_ok=True)
    baixar_dados()
    con, info = carregar_banco()
    r = rodar_consultas(con)
    con.close()

    t, conclusoes, tabela = calcular_numeros(r, info)
    ordem = r["02_ranking_cidades"]["cidade"].tolist()
    grafico_ranking(r["02_ranking_cidades"], t["periodo12"])
    grafico_mensal(r["01_preco_mensal_regiao"])
    grafico_etanol(r["03_etanol_compensa"], ordem)
    grafico_diferenca(r["04_diferenca_na_cidade"])
    bai = r["05_bairros"]
    grafico_bairros(bai, bai["gasolina"].iloc[0] - bai["diferenca_media_regiao"].iloc[0])

    (RESULTADOS / "numeros.json").write_text(
        json.dumps({"texto": t, "conclusoes": conclusoes}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    (RESULTADOS / "conclusoes.md").write_text(
        "\n".join(f"{i}. {c}" for i, c in enumerate(conclusoes, start=1)) + "\n",
        encoding="utf-8")
    gerar_painel(t, conclusoes, tabela)

    print("\nConclusões")
    for i, c in enumerate(conclusoes, start=1):
        print(f"  {i}. {c}")
    print("\nPronto: graficos/, resultados/ e painel.html atualizados.")


if __name__ == "__main__":
    main()
