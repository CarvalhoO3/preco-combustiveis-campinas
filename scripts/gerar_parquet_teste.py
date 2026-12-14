"""Gera um Parquet PEQUENO com dados INVENTADOS (não são da ANP) para testar o dbt.

Mesmo esquema do Parquet que o baixar.py grava (colunas em texto, nomes padronizados).
Todo posto se chama "POSTO TESTE ..." e arquivo_origem = "TESTE-SINTETICO", para não
haver chance de confundir com dado real. As datas terminam na semana atual, para o teste
de atualização (menos de 45 dias) passar.

Uso: python scripts/gerar_parquet_teste.py teste/dados_sinteticos/precos_teste.parquet
"""
import random
import sys
from datetime import date, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

random.seed(42)
destino = Path(sys.argv[1] if len(sys.argv) > 1 else "teste/dados_sinteticos/precos_teste.parquet")
destino.parent.mkdir(parents=True, exist_ok=True)

postos = [  # (cnpj, bairro, bandeira, municipio)
    ("00.000.000/0001-01", "SÍTIO DO TESTE", "PETROBRAS DISTRIBUIDORA S.A.", "CAMPINAS"),
    (" 00000000000102", "Sítio do Teste", "BRANCA", "CAMPINAS"),              # CNPJ sem máscara
    ("00.000.000/0001-03", "JD. DO TESTE", "VIBRA ENERGIA", "CAMPINAS"),  # bairro abreviado
    ("00.000.000/0001-04", "JARDIM DO TESTE", "BRANCA", "CAMPINAS"),
    ("00.000.000/0001-05", "BAIRRO DO TESTE", "RAIZEN", "CAMPINAS"),
    ("00.000.000/0001-06", "", "BRANCA", "CAMPINAS"),            # bairro vazio
    ("00.000.000/0001-07", "BAIRRO DE OUTRA CIDADE", "VIBRA", "VALINHOS"),        # fora de Campinas
]
produtos = {  # produto ANP -> (preço base, unidade)
    "GASOLINA": (6.10, "R$ / litro"), "GASOLINA ADITIVADA": (6.40, "R$ / litro"),
    "ETANOL": (4.20, "R$ / litro"), "DIESEL S10": (6.00, "R$ / litro"),
    "DIESEL": (5.90, "R$ / litro"), "GNV": (4.90, "R$ / m3"),
}

hoje = date.today()
linhas = []
for semana in range(20):  # 20 semanas até a atual
    dia_base = hoje - timedelta(days=7 * semana)
    for cnpj, bairro, bandeira, municipio in postos:
        desconto = -0.15 if bandeira == "BRANCA" else 0.0
        for produto, (base, unidade) in produtos.items():
            if produto == "GNV" and cnpj[-1] not in "13":
                continue
            dia = dia_base - timedelta(days=random.randint(0, 2))
            preco = base + desconto + random.uniform(-0.3, 0.3) + 0.01 * semana
            if produto == "ETANOL" and semana % 3 == 0:
                preco -= 0.4  # algumas semanas em que o etanol compensa
            vezes = 2 if (semana == 1 and cnpj.endswith("01")) else 1  # coleta repetida na semana
            for _ in range(vezes):
                linhas.append({
                    "regiao": "SE", "estado": "SP", "municipio": municipio,
                    "revenda": f"POSTO TESTE {cnpj[-2:]} LTDA", "cnpj": cnpj,
                    "rua": "RUA DE TESTE", "numero": "100", "complemento": "",
                    "bairro": bairro, "cep": "13000-000", "produto": produto,
                    "data_coleta": dia.strftime("%d/%m/%Y"),
                    "valor_venda": f"{preco:.2f}".replace(".", ","), "valor_compra": "",
                    "unidade": unidade, "bandeira": bandeira,
                    "municipio_norm": municipio, "arquivo_origem": "TESTE-SINTETICO",
                })

# Algumas coletas antigas (jul/2020) com Valor de Compra, para o mart_margem ter conteúdo.
for cnpj, bairro, bandeira, municipio in postos[:4]:
    for produto in ("GASOLINA", "ETANOL"):
        base = produtos[produto][0] - 1.5
        linhas.append({
            "regiao": "SE", "estado": "SP", "municipio": municipio,
            "revenda": f"POSTO TESTE {cnpj[-2:]} LTDA", "cnpj": cnpj,
            "rua": "RUA DE TESTE", "numero": "100", "complemento": "",
            "bairro": bairro, "cep": "13000-000", "produto": produto,
            "data_coleta": "15/07/2020",
            "valor_venda": f"{base:.2f}".replace(".", ","),
            "valor_compra": f"{base - 0.4:.4f}".replace(".", ","),
            "unidade": "R$ / litro", "bandeira": bandeira,
            "municipio_norm": municipio, "arquivo_origem": "TESTE-SINTETICO",
        })

tabela = pa.Table.from_pylist(linhas)
tabela = tabela.replace_schema_metadata({"aviso": "DADOS INVENTADOS PARA TESTE - NAO USAR EM ANALISE"})
pq.write_table(tabela, destino)
print(f"{len(linhas)} linhas sintéticas gravadas em {destino}")
