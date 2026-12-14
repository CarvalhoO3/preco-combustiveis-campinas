"""Monta o painel.html a partir do painel_modelo.html e dos arquivos de resultados/.

O modelo tem dois tipos de marcação:
  {{chave.com.pontos}}   texto de resultados/numeros.json (ou {{chave|sem_sinal}} para o valor sem sinal,
                         {{chave|extenso}} para escrever 1 a 3 por extenso);
  /*DADOS*/              onde entra o JSON com as séries agregadas dos CSVs (para os gráficos).
Chave que não existe no numeros.json interrompe o script: nenhum número do painel é digitado à mão.

Uso: python painel.py   (depois do analise.py)
"""
import json
import re
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent
RES = RAIZ / "resultados"
NOMES = {"GASOLINA_COMUM": "gasolina", "ETANOL": "etanol"}

EXTENSO = {1: "um", 2: "dois", 3: "três"}

numeros = json.loads((RES / "numeros.json").read_text(encoding="utf-8"))


def texto(chave: str) -> str:
    caminho, _, opcao = chave.partition("|")
    no = numeros
    for parte in caminho.split("."):
        if not isinstance(no, dict) or parte not in no:
            raise KeyError(f"chave ausente em numeros.json: {caminho}")
        no = no[parte]
    if opcao == "sem_sinal":
        return no.get("texto_sem_sinal", no["texto"])
    if opcao == "extenso":   # número pequeno no meio da frase: 1 vira "um"
        return EXTENSO.get(no["valor"], no["texto"])
    return no["texto"]


def r(x, casas=4):
    return None if pd.isna(x) else round(float(x), casas)


# ---------------------------------------------------------------- séries para os gráficos
indice = pd.read_csv(RES / "d_indice_semanal.csv")
etanol = pd.read_csv(RES / "b_etanol_semanal.csv")
etanol_ano = pd.read_csv(RES / "b_etanol_por_ano.csv")
bandeira = pd.read_csv(RES / "a_bandeira_mesmo_bairro_por_ano.csv")
repasse = pd.read_csv(RES / "d_repasse.csv")
bairros = pd.read_csv(RES / "c_bairros.csv")
bairros_ano = pd.read_csv(RES / "c_bairros_por_ano.csv")

dados = {
    "indice": {NOMES[p]: [[s, r(v, 3)] for s, v in zip(g["semana_inicio"], g["indice_reais"])]
               for p, g in indice.groupby("produto")},
    "razao": [[s, r(v), r(lo), r(hi), int(pe), int(pg)] for s, v, lo, hi, pe, pg in zip(
        etanol["semana_inicio"], etanol["razao_mart"], etanol["ic95_inf"], etanol["ic95_sup"],
        etanol["qtd_postos_etanol"], etanol["qtd_postos_gasolina"])],
    "etanol_ano": [{"ano": a, "semanas": int(s), "compensou": int(c)} for a, s, c in zip(
        etanol_ano["ano"], etanol_ano["semanas"], etanol_ano["semanas_compensou"]) if a != "total"],
    "bandeira_ano": [{"produto": NOMES[p], "ano": a, "dif": r(d, 3), "pares": int(n), "mais_barata": r(m, 3)}
                     for p, a, d, n, m in zip(bandeira["produto"], bandeira["ano"],
                                              bandeira["diferenca_media_reais"], bandeira["pares_bairro_semana"],
                                              bandeira["pct_pares_branca_mais_barata"]) if a != "total"],
    "repasse": [{"produto": NOMES[p], "k": k, "pct": r(v, 3), "lo": r(lo, 3), "hi": r(hi, 3), "eventos": int(n)}
                for p, k, v, lo, hi, n in zip(repasse["produto"], repasse["semanas_depois"],
                                              repasse["pct_postos_que_subiram"], repasse["pct_subiram_ic95_inf"],
                                              repasse["pct_subiram_ic95_sup"], repasse["eventos_usados"])],
}

# c) cada bairro regular: diferença média para a mediana da cidade em 2019 a 2022 e em 2023 a 2026
# (mesma conta da estabilidade no analise.py). O painel não mostra o nome do bairro.
pontos = {}
for p, g in bairros_ano.groupby("produto"):
    p1 = g[g["ano"] <= 2022].groupby("bairro")["diferenca_pct"].mean()
    p2 = g[g["ano"] >= 2023].groupby("bairro")["diferenca_pct"].mean()
    par = pd.concat([p1, p2], axis=1, keys=["p1", "p2"]).dropna()
    postos = bairros[bairros["produto"] == p].set_index("bairro")["postos_no_periodo"]
    pontos[NOMES[p]] = sorted([[r(a), r(b), int(postos[nome])] for nome, a, b in
                               zip(par.index, par["p1"], par["p2"])])
dados["bairros"] = pontos

# ---------------------------------------------------------------- montagem
modelo = (RAIZ / "painel_modelo.html").read_text(encoding="utf-8")
html = re.sub(r"\{\{([^{}]+)\}\}", lambda m: texto(m.group(1).strip()), modelo)
html = html.replace("/*DADOS*/", json.dumps(dados, ensure_ascii=False, separators=(",", ":")))
(RAIZ / "painel.html").write_text(html, encoding="utf-8")
print("painel.html gerado")
