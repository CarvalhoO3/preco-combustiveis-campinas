# Perfil dos dados de Campinas (fase 1: viabilidade)

Este é o perfil da fase 1, feito antes da padronização dos dados. Os números finais estão em `resultados/`.

Data do levantamento: 14/12/2026. Números gerados pelo `perfil.py` a partir dos Parquet do `baixar.py`.

## Fonte e licença

- Fonte: [Série Histórica de Preços de Combustíveis](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/serie-historica-de-precos-de-combustiveis), ANP. Pesquisa semanal de preços (Levantamento de Preços de Combustíveis, LPC) feita por empresa contratada numa amostra de postos.
- Arquivos usados: semestrais de combustíveis automotivos de 2019/1 a 2026/1 (todos os produtos) e mensais de jul a nov/2026 (gasolina/etanol e diesel/GNV), que ainda não têm arquivo semestral. Período: 02/01/2019 a 30/11/2026.
- Licença: o corpo da página do conjunto e o PDF de metadados não nomeiam licença para os dados. O rodapé do portal gov.br diz que "todo o conteúdo deste site está publicado sob a licença Creative Commons Atribuição-SemDerivações 3.0 Não Adaptada", texto genérico do site inteiro. A ficha do conjunto no dados.gov.br não abriu sem navegador (a página depende de JavaScript), então não deu para conferir o campo "Licença" de lá. Registro: como a ANP é autarquia federal, vale o [Decreto 8.777/2016](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm) (art. 2º, III e art. 3º, IV): dado aberto federal com reuso livre, citando a fonte.
- CNPJ, nome e endereço do posto: são de pessoa jurídica e públicos na própria base. Regra do projeto: ranquear bairros e bandeiras, nunca destacar posto pelo nome.

## Tamanho

| | Campinas |
|---|---|
| Linhas (posto x produto x dia) | 49.141 |
| Postos distintos (CNPJ) | 174 |
| Semanas com coleta | 399 |
| Bairros distintos (escrita original) | 115 |

Região Metropolitana: dos 20 municípios da RMC, só 11 aparecem na amostra da ANP (Campinas, Sumaré, Indaiatuba, Americana, Valinhos, Hortolândia, Paulínia, Itatiba, Vinhedo, Santa Bárbara d'Oeste, Cosmópolis). O `baixar.py` guarda os 11; o perfil abaixo é só de Campinas.

## Quantos postos a pesquisa cobre

| Ano | Postos no ano | Postos por semana (gasolina, mediana) | Postos por mês (mediana) | Semanas sem coleta |
|---|---|---|---|---|
| 2019 | 168 | 43 | 167 | 0 |
| 2020 | 167 | 42 | 141 | 10 |
| 2021 | 102 | 42 | 46 | 0 |
| 2022 | 129 | 40 | 50 | 3 |
| 2023 | 93 | 24 | 45,5 | 1 |
| 2024 | 97 | 25 | 44,5 | 1 |
| 2025 | 116 | 25 | 58,5 | 0 |
| 2026 (até nov) | 107 | 25 | 50 | 0 |

- A amostra caiu pela metade: de cerca de 42 postos por semana (2019 a 2022) para cerca de 25 (2023 em diante).
- Buraco grande: nenhuma coleta de 24/08/2020 a 26/10/2020 (10 semanas). Semanas fracas isoladas: uma de 2023 com 8 postos e uma de 2025 com 6.
- Cada posto não é visitado toda semana: em 2023 em diante, o intervalo mais comum entre duas visitas ao mesmo posto é 7 dias, depois 14; em 2019 a 2022 era 7 ou 28 dias. No geral, 48,4% das observações têm o mesmo posto na semana anterior e 88,2% em até 4 semanas antes.
- Por posto: mediana de 59 semanas observadas; 95 postos têm 52 semanas ou mais; 5 têm menos de 10.
- A coleta de uma semana se espalha por 1 a 5 dias (195 semanas com 1 dia, 108 com 2, 87 com 3).

## Bandeira

- Postos por bandeira (2019 a 2026): branca 77, Ipiranga 63, Raízen 49, Petrobras Distribuidora 28, Vibra 23, Vibra Energia 22, Ale 2, Rodoil 1. Petrobras Distribuidora, Vibra Energia e Vibra são a mesma rede com nomes de épocas diferentes (troca em mar/2021 e jul/2023) e precisam ser unidas.
- Por ano, entre 27 e 67 postos brancos e entre 62 e 119 bandeirados (gasolina).
- Na mesma semana: 398 das 399 semanas têm os dois tipos; 359 têm pelo menos 5 de cada. Mediana por semana: 8 brancos e 21 bandeirados.
- No mesmo bairro e mesma semana: 742 pares bairro-semana com os dois tipos, em 22 bairros e 307 semanas.
- 43 dos 174 postos trocaram entre branca e bandeirada no período (66 mudaram o nome da bandeira, contando a troca Petrobras > Vibra).

## Bairro

- 115 grafias de bairro; padronizando só "JD", "PQ" e "VL" já caem para 108. Há variações como "JD." e "JARDIM" para o mesmo bairro. Nenhuma linha sem bairro e nenhuma sem CEP (162 CEPs para 174 postos).
- Bairros com 3 postos ou mais no período todo: 17 (6 com 5 ou mais); 89 bairros têm 1 posto só.
- Por ano, bairros com 3 postos ou mais: 14 a 15 (2019 e 2020), 4 a 9 (2021 em diante). Nos últimos 12 meses (dez/25 a nov/26): 6.
- Bairros com 2 postos ou mais em pelo menos metade dos 32 trimestres: 13 (pelos códigos de `resultados/c_bairros.csv`: B01 a B07 e B09 a B14; o B08 entrou depois, quando a padronização juntou as grafias dele).

## Nulos, formatos e valores estranhos

- Nenhum vazio em CNPJ, rua, número, bairro, CEP, bandeira, data ou valor de venda. Nenhum valor de venda ilegível.
- Mesmo posto, produto e dia repetido: 0. Mesmo posto e produto com 2 coletas na mesma semana: 28 casos em 49.113.
- Colunas: as mesmas 16, com os mesmos nomes, em todos os 25 arquivos de 2019 a 2026.
- Codificação: 24 arquivos em UTF-8 com BOM; o semestral de 2021/2 vem em Latin-1. Separador sempre ";" e vírgula decimal.
- CNPJ: vem com máscara (00.000.000/0000-00) na maioria dos arquivos e só com dígitos em parte de 2025 (2.686 linhas). São 270 textos diferentes para 174 CNPJs; é preciso guardar só os 14 dígitos. O nome do posto também muda: 189 nomes para 174 CNPJs.
- Unidade do GNV aparece como "R$ / m3" e "R$ / m³".
- Produtos: gasolina, etanol, diesel, diesel S10 e GNV desde 2019; gasolina aditivada só a partir de 2020. GNV tem poucos postos (4 a 12 por ano).
- Faixa de preço sem absurdos na gasolina (R$ 3,36 a R$ 7,19) e no etanol (R$ 2,00 a R$ 6,59). Preço mais de 25% longe da mediana do mês, acima ou abaixo: 0 na gasolina, 4 no etanol, mas 218 no diesel e 205 no diesel S10, quase todos de 2023 em diante (diesel a cerca de R$ 7,30 a R$ 8,10 com mediana de R$ 5,60 a R$ 6,10). A regra que ficou no dbt (`int_diesel_outliers`) só marca o que passa 25% acima da mediana e pega as mesmas 423 coletas de diesel (`diesel.todo_periodo` em `resultados/numeros.json`). Precisa ser investigado antes de usar diesel.
- Detalhe de calendário: 02/01/2019 cai na semana que começa em 31/12/2018, por isso aparece uma "semana de 2018".

## Valor de Compra

- O PDF de metadados diz: preço de distribuição (da distribuidora para o posto), "série disponível até agosto de 2020".
- Em Campinas: preenchido em 5.989 de 7.080 linhas de 2019 e 2.181 de 5.734 de 2020; última data com valor: 17/08/2020; zero linhas de 2021 em diante.
- Cobre 86 semanas (jan/2019 a ago/2020): gasolina 2.680 observações em 159 postos, etanol 2.687 em 159, diesel 1.046, diesel S10 1.757. GNV nunca tem.
- Nenhum caso de compra maior ou igual à venda. Margem bruta mediana (venda menos compra): gasolina R$ 0,41, etanol R$ 0,33, diesel R$ 0,38, diesel S10 R$ 0,40.

## Viabilidade das perguntas

| Pergunta | Veredito | Número que sustenta |
|---|---|---|
| a) Bandeira branca é mais barata, mesmo produto e semana (e bairro)? | VIÁVEL | 398 de 399 semanas com os dois tipos (359 com 5 ou mais de cada). No mesmo bairro e semana: 742 pares em 22 bairros, branca mais barata em 93,9% deles, diferença média de R$ 0,22 na gasolina. 43 postos trocaram de tipo, o que permite comparar o mesmo posto antes e depois. |
| b) Em quantas semanas o etanol valeu a pena (até 70% da gasolina)? | VIÁVEL | 399 semanas com os dois preços; em 263 o etanol médio ficou em 70% ou menos da gasolina média. Por ano: 2019 47 de 52, 2020 30 de 42, 2021 3 de 52, 2022 11 de 49, 2023 29 de 51, 2024 52 de 52, 2025 50 de 52, 2026 40 de 48. |
| c) Bairros mais caros e se a diferença é estável | FRACA | Só 17 bairros chegam a 3 postos no período todo e só 6 nos últimos 12 meses; 89 bairros têm um posto só, então "bairro" quase vira "posto". 13 bairros têm 2 postos ou mais em pelo menos metade dos 32 trimestres. Dá para fazer com esses 13 bairros por trimestre, ou trocando bairro por região maior (prefixo de CEP ou macrozona). |
| d) Quando a média sobe, em quantas semanas os postos acompanham | FRACA | Cerca de 25 postos por semana e o mesmo posto volta na semana seguinte em 48,4% das vezes (resolução real de 1 a 2 semanas). Houve 36 semanas com alta de 2% ou mais na média da gasolina (20 com 3% ou mais). Entre visitas com até 14 dias, o preço mudou em 35,9% dos casos. Dá para um estudo de evento em escala de semanas, melhor ainda se o gatilho for um reajuste da Petrobras (dado de fora). |
| e) Margem (venda menos compra) até 2020 | VIÁVEL, curta | 86 semanas (jan/2019 a ago/2020), cerca de 2.700 observações de gasolina e de etanol em 159 postos. Pega o começo da pandemia; não existe nada depois de 17/08/2020. |

## Recomendação

Manter a), b) e e) como estão. Manter c) reformulada: 13 bairros com coleta frequente, por trimestre, ou agrupando por região. Manter d) como pergunta secundária, com estudo de evento por semana e ressalva clara de amostra.
