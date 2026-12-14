# Preço da bomba em Campinas

Português · [English](README.en.md)

Num mesmo bairro e na mesma semana, o posto de bandeira branca de Campinas cobrou em média **R$ 0,22 a menos** pelo litro da gasolina comum que o posto bandeirado (intervalo de 95%: R$ 0,19 a R$ 0,29 a menos). A conta usa a pesquisa semanal da ANP de 31/12/2018 a 30/11/2026, com 174 postos e 399 semanas de coleta. No mesmo período, o etanol custou até 70% da gasolina em 263 das 399 semanas.

Painel: https://carvalhoo3.github.io/preco-combustiveis-campinas/painel.html

Este repositório começou como uma análise em SQLite dos preços de Campinas e cidades vizinhas. Esta versão refaz o projeto como pipeline: baixa os arquivos da ANP toda semana, monta as tabelas com dbt e testa os dados antes de qualquer número sair.

## Caminho dos dados

```
ANP: CSV semestrais e mensais (gov.br)
   │  baixar.py  (Python: baixa, confere, padroniza)
   ▼
dados/parquet/*.parquet
   │  dbt build  (DuckDB local, ou MotherDuck quando há token)
   ▼
staging ─► intermediate ─► marts      + testes do dbt
   │  analise.py  (consultas de sql/ + bootstrap em numpy)
   ▼
resultados/*.csv  e  resultados/numeros.json
   │  painel.py  (painel_modelo.html + dados agregados)
   ▼
painel.html no GitHub Pages, com a documentação do dbt em /docs

GitHub Actions: toda terça baixa o que é novo, roda dbt build e publica o site.
Em pull request, o mesmo dbt roda sobre dados sintéticos.
```

## O que os dados respondem

### a) Bandeira branca cobra menos?

Só comparo postos do mesmo bairro, na mesma semana e com o mesmo produto: 855 pares de bairro e semana na gasolina, em 322 semanas. O posto branco cobrou R$ 0,22 a menos por litro (4,3%) e foi o mais barato em 94% dos pares. No etanol, R$ 0,20 a menos (intervalo de R$ 0,17 a R$ 0,25).

Conferi de um jeito mais duro com os 43 postos que trocaram entre branca e bandeirada no período. Com efeito fixo de posto e de semana, cada posto é comparado com ele mesmo: a gasolina saiu R$ 0,11 mais barata nas semanas como branca (intervalo de R$ 0,05 a R$ 0,17, p < 0,001, erro-padrão agrupado por posto). A diferença dentro do mesmo posto fica na metade da diferença entre postos diferentes.

Por ano, a diferença da gasolina foi de R$ 0,12 em 2021 a R$ 0,42 em 2023.

### b) Em quantas semanas o etanol valeu a pena?

Em 263 das 399 semanas (66%) a média do etanol ficou em até 70% da média da gasolina. Sorteando de novo os postos de cada semana, em 232 semanas o intervalo inteiro ficou abaixo de 70% e em 74 ele cruzou a linha. O ano pesa muito: 3 de 52 semanas em 2021, 51 de 51 em 2024.

### c) Existe bairro mais caro?

Só 14 bairros têm coleta regular (2 postos ou mais em pelo menos metade dos 32 trimestres). Seis deles têm menos de 4 postos no período inteiro e ficam sem leitura. Nos 8 restantes, nenhum fica acima da cidade com intervalo longe de zero. Na gasolina, 4 aparecem abaixo, com 4 a 6 postos cada. Como são 16 testes ao mesmo tempo (os 8 bairros na gasolina e no etanol), refiz a conta com a correção de Holm para comparações múltiplas: um deles continua abaixo mesmo assim, nos dois combustíveis (p ajustado de no máximo 0,016). Só que, com tão poucos postos, não dá para separar o efeito do bairro dos postos que a ANP visitou nele. Por isso não cito bairro por nome, e nos arquivos do repositório cada um aparece só com um código.

O que se repete é a ordem. A diferença de cada bairro para a cidade em 2019 a 2022 e em 2023 a 2026 tem correlação de Spearman de 0,85 na gasolina (intervalo de 0,55 a 0,97, p < 0,001 por permutação) e 0,60 no etanol.

### d) Quando o preço sobe, quantos postos acompanham?

Marquei como alta a semana em que o índice da cidade subiu 2% ou mais. Na semana da alta, 82% dos postos de gasolina visitados já cobravam mais que na visita anterior (intervalo de 71% a 92%), contra 11% em semanas calmas. No etanol, 71% contra 11%.

Esse número tem limite e eu deixo escrito. Ele mostra quantos postos já sobem o preço na semana da alta. Não mede atraso em dias, porque a coleta é semanal, nem atraso em relação ao custo da distribuidora, porque a ANP só publicou o preço de compra até 2020. E a semana 0 é em parte circular: a alta é detectada com os mesmos postos que depois aparecem subindo.

## Uma consulta do pipeline

A primeira versão da pergunta d usava esta consulta (`sql/05_media_semanal_cidade.sql`), que o `analise.py` ainda roda. Ela tira a média da cidade por semana e usa `LAG` para comparar com a semana anterior, só quando ela existe de fato:

```sql
with media as (
    select produto, semana_inicio, avg(preco_medio::double) as media_cidade, count(*) as qtd_postos
    from main.int_preco_posto_semana
    where produto in ('GASOLINA_COMUM', 'ETANOL')
    group by produto, semana_inicio
),

com_anterior as (
    select
        *,
        lag(media_cidade)  over (partition by produto order by semana_inicio) as media_anterior,
        lag(semana_inicio) over (partition by produto order by semana_inicio) as semana_anterior
    from media
)

select
    produto,
    semana_inicio,
    qtd_postos,
    media_cidade,
    media_anterior,
    media_cidade / media_anterior - 1                  as variacao_pct,
    semana_anterior = semana_inicio - interval 7 day   as anterior_e_consecutiva
from com_anterior
order by produto, semana_inicio
```

O `anterior_e_consecutiva` existe por causa do buraco de coleta do fim de agosto a outubro de 2020: sem ele, a primeira semana depois do buraco viraria uma alta falsa. Mesmo assim essa média me enganou, como conto mais abaixo.

## Testes do dbt

Os modelos ficam em três camadas: `stg_precos` limpa e padroniza (CNPJ só com dígitos, bandeira Petrobras Distribuidora e Vibra unidas, bairro com abreviações escritas por extenso), `int_preco_posto_semana` deixa um preço por posto, produto e semana, e os marts respondem às perguntas. Cada modelo declara o grão e testa:

- `unique` e `not_null` na chave do grão;
- `accepted_values` em produto e tipo de bandeira;
- um teste genérico próprio, `preco_plausivel`, com a faixa de preço em variável do projeto;
- testes singulares: CNPJ completo depois da limpeza, nenhum bairro do mart abaixo do mínimo de postos, margem só até a data em que a ANP parou de publicar o preço de compra, e coleta mais recente dentro do prazo definido em variável (é este que avisa quando a ANP atrasa);
- um aviso, sem quebrar o pipeline, que lista o diesel fora da curva.

## Decisões que tomei

Comecei a pergunta d com a média simples dos postos coletados. Antes de confiar nela, contei quantos postos de uma semana aparecem na semana anterior, e em 2019 quase nenhum: a ANP roda a amostra. A média subia quando entravam postos mais caros, sem posto nenhum mudar o preço. Troquei por um índice com efeito de posto e efeito de semana, e as semanas de alta de 2% na gasolina caíram de 36 para 26.

No intervalo da pergunta a, usei primeiro blocos de 8 semanas no bootstrap. Depois medi a autocorrelação da diferença semanal entre branca e bandeirada na gasolina: 0,46 de uma semana para a seguinte e ainda 0,45 com 13 semanas de distância. Passei o número principal para blocos de 26 semanas. Rodei também com 1, 4, 8 e 13: o intervalo da gasolina vai de R$ 0,21 a R$ 0,23 a menos (bloco de 1) até R$ 0,19 a R$ 0,29 a menos (bloco de 26), sempre longe de zero. Por ano mostro só a média, porque um ano tem dois blocos de 26 semanas.

Nos bairros, um bairro com 2 ou 3 postos tem pouquíssimas amostras possíveis no bootstrap e sai com um intervalo estreito que não merece. Fixei o mínimo em 4 postos para dar leitura, e mesmo acima disso preferi não apontar bairro.

Deixei o diesel fora dos marts: 7,9% das coletas desde 2023 estão mais de 25% acima da mediana do mês, e eu não descobri o motivo. Ficou um aviso no dbt.

Com semente fixa, duas rodadas ainda davam diferença no último dígito de uma coluna: o DuckDB soma em paralelo e a ordem das somas muda. Fixei a conexão da análise em uma thread e as rodadas passaram a gerar arquivos idênticos. O registro completo está em [DECISOES.md](DECISOES.md) e o perfil dos dados em [PERFIL.md](PERFIL.md).

## Limites

- A ANP pesquisa uma amostra, que caiu para cerca da metade dos postos por semana a partir de 2023. Não houve coleta do fim de agosto a outubro de 2020.
- O bairro é o que o pesquisador anotou. Padronizei as abreviações, mas a maioria dos bairros tem um posto só.
- A regra dos 70% é uma média de rendimento e a conta usa o preço médio da cidade.
- As comparações são de preço no mesmo lugar e na mesma semana. Elas não dizem por que o branco cobra menos.
- O painel e este texto não identificam posto por nome nem por CNPJ.

## Fonte e licença

[Série Histórica de Preços de Combustíveis](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/serie-historica-de-precos-de-combustiveis), da ANP. A página do conjunto não traz licença própria para os dados, e o rodapé genérico do site gov.br diz que o conteúdo do site está sob Creative Commons Atribuição-SemDerivações 3.0 Não Adaptada. Por isso o projeto se apoia no [Decreto 8.777/2016](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm), que trata o dado aberto federal como de livre utilização, citando a fonte. Os dados baixados ficam fora do Git; o repositório guarda só os resultados agregados. O código está sob a [licença MIT](LICENSE).

## Rodar na sua máquina

Python 3.10 ou mais novo:

```
python -m venv .venv
.venv\Scripts\activate            (no Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
python -I baixar.py
cd dbt
dbt build --profiles-dir .
cd ..
python -I analise.py
python -I painel.py
```

O `baixar.py` guarda os arquivos em `dados/` e pula o que já baixou. O `analise.py` lê o banco `dbt/combustivel.duckdb`, e o `painel.py` gera o `painel.html`.

## Próximos passos

- Ligar o MotherDuck com o token em Secret do Actions e publicar os marts em Parquet para o Power BI.
- Usar as datas de reajuste da Petrobras como gatilho da pergunta d, no lugar da alta medida nos próprios postos.
- Estender para os outros municípios da região que já estão nos arquivos baixados.
- Investigar o diesel antes de colocá-lo nos marts.
