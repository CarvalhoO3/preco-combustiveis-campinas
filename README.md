# Onde abastecer mais barato em Campinas e região

Projeto de portfólio de análise de dados com os preços de combustíveis que a ANP coleta nos postos, de dez/2024 a nov/2026.

**[Ver o painel](https://carvalhoo3.github.io/preco-combustiveis-campinas/painel.html)**

![Preço médio por cidade](graficos/ranking_cidades.png)

## Pergunta de negócio

Quem mora em Campinas ou numa cidade vizinha e quer gastar menos no posto: onde e quando sai mais barato abastecer?

1. Quanto custou o litro da gasolina comum e do etanol, mês a mês.
2. Quais cidades e quais bairros foram mais baratos.
3. Quanto muda o preço entre o posto mais caro e o mais barato da mesma cidade.
4. Em que meses o etanol compensou (regra dos 70% do preço da gasolina).
5. Quanto o preço subiu ou caiu no período.
6. Se posto de bandeira branca cobra menos.

## Dados

- Fonte: [Série Histórica de Preços de Combustíveis e de GLP](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/serie-historica-de-precos-de-combustiveis), da Agência Nacional do Petróleo, Gás Natural e Biocombustíveis (ANP). Uma empresa contratada pela ANP faz uma pesquisa semanal de preços numa amostra de postos.
- Licença: Creative Commons Attribution (CC BY), conforme a [página do conjunto no dados.gov.br](https://dados.gov.br/dados/conjuntos-dados/serie-historica-de-precos-de-combustiveis-e-de-glp); uso com crédito à fonte (ANP).
- Arquivos usados: os 24 CSVs mensais de "Etanol Hidratado + Gasolina C", de dez/2024 a nov/2026 (nov/2026 era o mês completo mais recente quando a análise foi feita). São cerca de 1,1 milhão de linhas no Brasil inteiro.
- Filtros: estado de SP; cidades Campinas, Jundiaí, Valinhos, Vinhedo, Indaiatuba, Sumaré, Hortolândia, Americana, Paulínia e Bragança Paulista; produtos gasolina comum e etanol (a gasolina aditivada ficou de fora). Amparo também foi pedida, mas não aparece na pesquisa da ANP.
- Depois do filtro: 23.313 preços coletados em 422 postos de 10 cidades.

Os CSVs não estão no repositório (são cerca de 190 MB). O `analise.py` baixa os arquivos direto do site da ANP na primeira vez que roda.

## O que foi feito

1. Conferência dos dados: o script conta as linhas de cada arquivo, confere se as datas caem no mês do arquivo, procura campos vazios e coletas repetidas (o mesmo posto, produto e dia) e mostra o menor e o maior preço. Não houve campo vazio nem coleta repetida, e nenhum preço fora do normal (gasolina entre R$ 4,99 e R$ 7,19; etanol entre R$ 2,95 e R$ 6,39), então nenhuma linha foi descartada.
2. Banco SQLite: as coletas da região viram uma tabela num banco SQLite em memória, montado com pandas. O CNPJ do posto vira um número, e o nome do posto não entra no banco.
3. 7 consultas SQL comentadas na pasta [`sql/`](sql/):
   - `01_preco_mensal_regiao.sql`: preço médio mensal na região
   - `02_ranking_cidades.sql`: ranking das cidades nos últimos 12 meses
   - `03_etanol_compensa.sql`: etanol como % da gasolina, por cidade e mês
   - `04_diferenca_na_cidade.sql`: posto mais barato x mais caro dentro de cada cidade
   - `05_bairros.sql`: bairros com a gasolina mais barata
   - `06_variacao_periodo.sql`: variação do primeiro para o último mês, por cidade
   - `07_bandeira.sql`: bandeira branca x grandes distribuidoras
4. Gráficos em [`graficos/`](graficos/), feitos com matplotlib.
5. Painel de uma página: [`painel.html`](painel.html), gerado pelo `analise.py` a partir do modelo `painel_modelo.html`, com os resultados dos CSVs embutidos. Dá para escolher a cidade e ver o preço médio, a faixa entre postos e os meses em que o etanol compensou; tem gráficos interativos (desenhados em SVG, sem biblioteca), uma calculadora de quanto se economiza por tanque e tabelas que ordenam por coluna. Funciona no celular e, sem JavaScript, mostra os gráficos em PNG e as tabelas.
6. O resultado de cada consulta fica em CSV na pasta `resultados/`.

Cuidados nas contas:
- O mesmo posto pode ser visitado várias vezes no mês. Para ele não pesar mais que os outros, tiro primeiro a média de cada posto e depois a média entre postos.
- Ranking de cidades, bairros, diferença entre postos e bandeira usam os últimos 12 meses (dez/2025 a nov/2026), para refletir os preços mais recentes. A série mensal e a variação usam os 24 meses.
- Na diferença entre postos, só entram postos com pelo menos 3 coletas no período, para um preço isolado não decidir o resultado.
- No ranking de bairros, só entram bairros com pelo menos 3 postos pesquisados, para o resultado não apontar um posto específico. Os nomes de bairro vêm escritos de vários jeitos ("JD.", "JARDIM", com e sem acento), então o script escreve as abreviações por extenso e agrupa ignorando acentos; o nome exibido mantém o acento. Anhangabaú e Cambuí só aparecem sem acento na base, e o acento foi corrigido no nome exibido. Algumas grafias muito diferentes do mesmo bairro podem ter ficado separadas.
- A regra dos 70% é aproximada: o etanol rende cerca de 70% da gasolina, mas isso muda de carro para carro.
- A pesquisa da ANP é uma amostra: nem todo posto é visitado todo mês. Em alguns meses faltou coleta em Bragança Paulista (4 meses) e Paulínia (1 mês); essas células aparecem como "sem dado" no gráfico do etanol.
- Na comparação por bandeira, um posto que trocou de bandeira no período conta nos dois grupos.

## Conclusões

Números gerados pelo `analise.py` (também em `resultados/conclusoes.md` e `resultados/numeros.json`):

1. Cidade mais barata: nos últimos 12 meses (dez/25 a nov/26), Paulínia teve a gasolina comum mais barata, R$ 6,21 o litro em média, e Bragança Paulista a mais cara, R$ 6,46 (R$ 0,25 a mais por litro, cerca de R$ 13 num tanque de 50 litros). No etanol, a mais barata foi Paulínia (R$ 3,99).
2. A diferença entre postos da mesma cidade foi bem maior que entre as médias das cidades: em Campinas, entre 82 postos, a média do mais caro ficou R$ 1,12 acima da do mais barato (19,4%, ou cerca de R$ 56 em 50 litros), contra R$ 0,25 entre a cidade mais barata e a mais cara. Em seguida vem Sumaré, com R$ 1,04 por litro (cerca de R$ 52 em 50 litros).
3. Etanol x gasolina: na média da região, o etanol ficou em 70% ou menos do preço da gasolina em 22 dos 24 meses (ficaram de fora: jan/26 e fev/26). O melhor mês foi ago/26 (58,5%) e o pior, fev/26 (72,2%). Olhando cada cidade mês a mês, o etanol compensou em 211 de 235 combinações de cidade e mês.
4. Bairros: entre 16 bairros com 3 postos ou mais pesquisados, a gasolina mais barata foi em Ponte Preta (Campinas), R$ 5,97 o litro, R$ 0,35 abaixo da média da região (R$ 6,32).
5. Variação no período: de dez/24 a nov/26, a gasolina comum subiu 7,1% na região (R$ 5,93 para R$ 6,35) e o etanol subiu 4,6% (R$ 3,93 para R$ 4,11). O mês mais barato da gasolina foi dez/24 (R$ 5,93) e o mais caro, abr/26 (R$ 6,57).
6. Bandeira: os 141 postos de bandeira branca (sem distribuidora exclusiva) cobraram em média R$ 6,16 pela gasolina comum, R$ 0,25 a menos que a média dos postos Ipiranga, Raízen (Shell) e Vibra (BR), R$ 6,41.

Na prática: a diferença entre cidades é pequena perto da diferença entre postos da mesma cidade, e em quase todo o período o etanol ficou abaixo dos 70% da gasolina. São dados históricos; o preço de hoje pode ser outro.

![Etanol como % da gasolina](graficos/etanol_compensa.png)

![Posto mais barato x mais caro](graficos/diferenca_na_cidade.png)

## Como rodar

Precisa de Python 3.10 ou mais novo, com pandas, matplotlib e requests:

```
python -m pip install pandas matplotlib requests
```

Depois, dentro da pasta do projeto:

```
python -I analise.py
```

Na primeira vez o script baixa os 24 CSVs da ANP para a pasta `dados/` (cerca de 190 MB). Em seguida gera `graficos/`, `resultados/` e `painel.html`.

O `-I` faz o Python ignorar pacotes instalados só para o seu usuário. Se aparecer "No module named pandas", instale num ambiente virtual (`python -m venv .venv`, ative e rode o pip de novo) ou rode sem o `-I`.

Para baixar os arquivos à mão (PowerShell), use os links que estão no dicionário `ARQUIVOS`, no começo do `analise.py`. Exemplo:

```powershell
mkdir dados
curl.exe -L -o dados\gasolina-etanol-2026-11.csv "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/arquivos/shpc/dsan/2026/11-gasolina-etanol.csv"
```

## Ferramentas

SQL (SQLite), Python, pandas, matplotlib, HTML/CSS, JavaScript e SVG.
