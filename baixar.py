"""Baixa a Série Histórica de Preços de Combustíveis da ANP e guarda só Campinas e RMC.

Fonte: https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/serie-historica-de-precos-de-combustiveis

O que o script faz:
1. Lê a página oficial da ANP e acha os links dos arquivos (os nomes não seguem um padrão fixo).
2. Usa os arquivos SEMESTRAIS de combustíveis automotivos de 2019 em diante (trazem todos os
   produtos: gasolina, etanol, diesel e GNV) e os arquivos MENSAIS (gasolina/etanol e
   diesel/GNV) só para os meses que ainda não têm arquivo semestral.
3. Baixa cada arquivo para dados/brutos/ (pula se já existe).
4. Filtra SP + os 20 municípios da Região Metropolitana de Campinas e grava um Parquet por
   arquivo em dados/parquet/ (pula se o Parquet já existe).
5. Grava dados/manifesto.json com as colunas originais e a contagem de linhas de cada arquivo.

Os arquivos baixados são tratados só como dados: o script lê texto CSV (direto ou de dentro
do .zip, sem extrair para o disco) e nada é executado.

Uso:
    python -I baixar.py               # Campinas + RMC
    python -I baixar.py --so-campinas # só Campinas
"""
import argparse
import io
import json
import re
import sys
import time
import unicodedata
import zipfile
from pathlib import Path
from urllib.parse import urljoin, urlparse

import pandas as pd
import requests

PAGINA = ("https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/"
          "serie-historica-de-precos-de-combustiveis")
ANO_INICIAL = 2019
PASTA = Path(__file__).resolve().parent
BRUTOS = PASTA / "dados" / "brutos"
PARQUET = PASTA / "dados" / "parquet"
MANIFESTO = PASTA / "dados" / "manifesto.json"
CABECALHO = {"User-Agent": "Mozilla/5.0 (estudo de dados abertos)"}

# Região Metropolitana de Campinas (20 municípios), já sem acento e em maiúsculas
RMC = {
    "AMERICANA", "ARTUR NOGUEIRA", "CAMPINAS", "COSMOPOLIS", "ENGENHEIRO COELHO",
    "HOLAMBRA", "HORTOLANDIA", "INDAIATUBA", "ITATIBA", "JAGUARIUNA", "MONTE MOR",
    "MORUNGABA", "NOVA ODESSA", "PAULINIA", "PEDREIRA", "SANTA BARBARA DOESTE",
    "SANTO ANTONIO DE POSSE", "SUMARE", "VALINHOS", "VINHEDO",
}

# nome original da coluna (normalizado) -> nome padrão
COLUNAS = {
    "regiao sigla": "regiao", "estado sigla": "estado", "municipio": "municipio",
    "revenda": "revenda", "cnpj da revenda": "cnpj", "nome da rua": "rua",
    "numero rua": "numero", "complemento": "complemento", "bairro": "bairro", "cep": "cep",
    "produto": "produto", "data da coleta": "data_coleta", "valor de venda": "valor_venda",
    "valor de compra": "valor_compra", "unidade de medida": "unidade", "bandeira": "bandeira",
}


def sem_acento(texto):
    texto = unicodedata.normalize("NFKD", str(texto))
    return "".join(c for c in texto if not unicodedata.combining(c))


def norm_coluna(nome):
    nome = sem_acento(nome).replace("﻿", "").lower()
    return re.sub(r"[^a-z ]", "", re.sub(r"\s*-\s*", " ", nome)).strip()


def norm_municipio(nome):
    return re.sub(r"[^A-Z ]", "", sem_acento(nome).upper()).strip()


def link_do_governo(url):
    """Só aceita link https cujo domínio termine em gov.br."""
    partes = urlparse(url)
    dominio = (partes.hostname or "").lower()
    return partes.scheme == "https" and (dominio == "gov.br" or dominio.endswith(".gov.br"))


def listar_arquivos():
    """Lê a página da ANP e devolve a lista de arquivos a usar."""
    html = requests.get(PAGINA, headers=CABECALHO, timeout=60).text
    links = re.findall(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', html, flags=re.S)
    semestres, mensais = {}, {}
    for href, texto in links:
        href = urljoin(PAGINA, href)
        if not link_do_governo(href):
            continue
        texto = re.sub(r"<[^>]+>", "", texto)
        if "/shpc/dsas/ca/" in href:
            m = re.search(r"(\d)\D{1,8}semestre de (\d{4})", texto)
            if m and int(m.group(2)) >= ANO_INICIAL:
                chave = f"{m.group(2)}-S{m.group(1)}"
                semestres[chave] = href
        m = re.search(r"/shpc/dsan/(\d{4})/([^/]+)$", href)
        if m and int(m.group(1)) >= ANO_INICIAL:
            nome = m.group(2)
            tipo = ("gasolina-etanol" if "gasolina-etanol" in nome
                    else "diesel-gnv" if "diesel-gnv" in nome else None)
            mes = re.search(r"(?:^|-)(0[1-9]|1[0-2])(?=[-.]|$)", nome)
            if tipo and mes:
                mensais[(f"{m.group(1)}-{mes.group(1)}", tipo)] = href
    # meses já cobertos por algum semestre
    cobertos = set()
    for chave in semestres:
        ano, s = chave.split("-S")
        for mes in (range(1, 7) if s == "1" else range(7, 13)):
            cobertos.add(f"{ano}-{mes:02d}")
    lista = [(f"semestral-{k}", url) for k, url in sorted(semestres.items())]
    lista += [(f"mensal-{mes}-{tipo}", url) for (mes, tipo), url in sorted(mensais.items())
              if mes not in cobertos]
    return lista


def baixar(ident, url):
    extensao = ".zip" if url.lower().endswith(".zip") else ".csv"
    destino = BRUTOS / f"{ident}{extensao}"
    if destino.exists():
        return destino
    print(f"  baixando {url}")
    temporario = destino.with_suffix(destino.suffix + ".parte")
    for tentativa in range(1, 6):  # o servidor da ANP às vezes derruba a conexão
        try:
            with requests.get(url, headers=CABECALHO, timeout=600, stream=True) as r:
                r.raise_for_status()
                with open(temporario, "wb") as f:
                    for bloco in r.iter_content(1 << 20):
                        f.write(bloco)
            break
        except requests.RequestException as erro:
            if tentativa == 5:
                raise
            print(f"  falhou ({erro.__class__.__name__}), tentando de novo")
            time.sleep(10 * tentativa)
    # confere o formato pelo conteúdo, não pelo nome
    with open(temporario, "rb") as f:
        inicio = f.read(4)
    if inicio.startswith(b"PK"):
        destino = destino.with_suffix(".zip")
    temporario.replace(destino)
    return destino


def abrir_textos(caminho):
    """Devolve (nome, bytes) de cada CSV do arquivo (dentro do zip, se for zip)."""
    if zipfile.is_zipfile(caminho):
        with zipfile.ZipFile(caminho) as z:
            for info in z.infolist():
                if info.filename.lower().endswith(".csv") and not info.is_dir():
                    yield info.filename, z.read(info)
    else:
        yield caminho.name, caminho.read_bytes()


def ler_csv(conteudo):
    for codificacao in ("utf-8-sig", "latin-1"):
        try:
            texto = conteudo.decode(codificacao)
            break
        except UnicodeDecodeError:
            continue
    separador = ";" if texto[:2000].count(";") > texto[:2000].count(",") else ","
    df = pd.read_csv(io.StringIO(texto), sep=separador, dtype=str, keep_default_na=False)
    return df, codificacao, separador


def processar(ident, caminho, municipios):
    saida = PARQUET / f"{ident}.parquet"
    partes, info = [], {"arquivo": caminho.name, "membros": []}
    for nome, conteudo in abrir_textos(caminho):
        df, codificacao, separador = ler_csv(conteudo)
        colunas_originais = list(df.columns)
        df.columns = [COLUNAS.get(norm_coluna(c), norm_coluna(c)) for c in df.columns]
        total = len(df)
        mun = df["municipio"].map(norm_municipio)
        df = df[(df["estado"].str.strip() == "SP") & mun.isin(municipios)].copy()
        df["municipio_norm"] = mun[df.index]
        df["arquivo_origem"] = ident
        partes.append(df)
        info["membros"].append({
            "nome": nome, "codificacao": codificacao, "separador": separador,
            "colunas_originais": colunas_originais, "linhas_brasil": total,
            "linhas_filtradas": len(df),
        })
    df = pd.concat(partes, ignore_index=True)
    for col in ("valor_venda", "valor_compra"):
        if col in df.columns:
            df[f"{col}_num"] = pd.to_numeric(
                df[col].str.strip().str.replace(",", ".", regex=False), errors="coerce")
    df["data"] = pd.to_datetime(df["data_coleta"].str.strip(), format="%d/%m/%Y",
                                errors="coerce")
    df.to_parquet(saida, index=False)
    print(f"  {ident}: {len(df)} linhas gravadas")
    return info


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--so-campinas", action="store_true")
    args = parser.parse_args()
    municipios = {"CAMPINAS"} if args.so_campinas else RMC
    BRUTOS.mkdir(parents=True, exist_ok=True)
    PARQUET.mkdir(parents=True, exist_ok=True)
    manifesto = json.loads(MANIFESTO.read_text("utf-8")) if MANIFESTO.exists() else {}

    arquivos = listar_arquivos()
    print(f"{len(arquivos)} arquivos na página da ANP (de {ANO_INICIAL} em diante)")
    for ident, url in arquivos:
        if (PARQUET / f"{ident}.parquet").exists() and ident in manifesto:
            continue
        print(ident)
        caminho = baixar(ident, url)
        info = processar(ident, caminho, municipios)
        info["url"] = url
        manifesto[ident] = info
        MANIFESTO.write_text(json.dumps(manifesto, ensure_ascii=False, indent=1), "utf-8")
    print("pronto")


if __name__ == "__main__":
    sys.exit(main())
