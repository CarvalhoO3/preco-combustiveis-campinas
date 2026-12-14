# Decisões de método (fase 3)

Anotações do que escolhi no `analise.py` e por quê. Os números citados saem de `resultados/`.

## Bootstrap em blocos de 26 semanas (pergunta a)

A diferença entre posto de bandeira branca e bandeirado no mesmo bairro e na mesma semana não é independente de uma semana para a outra. Medi a autocorrelação da diferença semanal: 0,46 na gasolina e 0,51 no etanol de uma semana para a seguinte, e ainda 0,45 na gasolina e 0,51 no etanol com 13 semanas de distância (`a_bandeira.autocorrelacao` no `numeros.json`). Por isso reamostro blocos de semanas seguidas do calendário, e não pares soltos.

Na primeira versão usei blocos de 8 semanas. Revendo a autocorrelação, a dependência dura bem mais que dois meses, e o bloco de 8 deixava o intervalo estreito demais. Passei o número principal para blocos de 26 semanas (meio ano): na gasolina, R$ -0,29 a -0,19. O de 8 ficou na tabela de sensibilidade junto com 1, 4 e 13 (`a_bandeira_sensibilidade_bloco.csv`): o intervalo vai de R$ -0,23 a -0,21 (bloco de 1) até R$ -0,29 a -0,19 (bloco de 26). Fica mais largo com blocos maiores, mas nunca chega perto de zero. O intervalo que trata cada par como independente é o mais estreito de todos, e foi por isso que não o usei.

Dentro de um ano só cabem dois blocos de 26 semanas, e o intervalo por ano sai estreito sem merecer. Os intervalos por ano continuam no CSV, mas no README e no painel mostro por ano só a diferença média.

## Bairros com poucos postos (pergunta c)

Só entram bairros com coleta regular (2 postos ou mais em pelo menos metade dos trimestres). Sobram 14. O intervalo de cada bairro vem de reamostrar os postos dele, cada posto com todos os trimestres. Com 2 ou 3 postos isso quase não varia: com 2 postos só existem três amostras diferentes, e o intervalo sai estreito sem merecer. Então decidi que bairro com menos de 4 postos no período inteiro aparece na tabela com a leitura `poucos_postos` e eu não digo se está acima ou abaixo da cidade. São 6 dos 14.

Nos 8 com 4 postos ou mais, também não cito bairro por bairro. Na gasolina, 4 deles ficam abaixo da mediana com intervalo que não cruza zero, mas cada um tem de 4 a 6 postos, e o intervalo vem de reamostrar esses poucos postos: não dá para separar o bairro dos postos que a ANP visitou nele. Com a correção de Holm sobre os 16 testes (os 8 bairros na gasolina e no etanol), sobra um abaixo nos dois combustíveis (p ajustado de no máximo 0,016), e vale para ele o mesmo cuidado. O que o texto afirma é o que se sustenta com mais folga: nenhum bairro fica acima da cidade, e a ordem dos bairros se repete entre 2019 a 2022 e 2023 a 2026 (Spearman 0,85 na gasolina). O caso que me fez decidir foi um bairro de 2 postos: tem a maior diferença da gasolina (+3,1%) com um intervalo de 3,0% a 3,6%.

Nos arquivos do repositório o bairro aparece como código (B01, B02...), na ordem alfabética do nome. A tabela de código para nome fica em `dados/bairros_codigos.csv`, fora do Git.

A comparação é com a mediana da cidade no mesmo trimestre, só nos trimestres em que o bairro teve 2 postos ou mais.

## O que tentei na pergunta d e não funcionou

A primeira versão marcava "alta" quando a média simples dos postos coletados subia 2% de uma semana para a seguinte. Antes de confiar nisso, contei quantos postos de uma semana aparecem também na semana anterior. Em 2019 quase nenhum: a ANP roda a amostra, e o mesmo posto volta só algumas semanas depois. A média simples sobe quando entram postos mais caros, sem nenhum posto ter mudado o preço.

Troquei a média por um índice semanal com efeito de posto e efeito de semana (`d_indice_semanal.csv`): o efeito da semana é o nível de preço da cidade para um conjunto fixo de postos. Na gasolina, ele chega a ficar R$ 0,11 longe da média simples da mesma semana. Com o índice, as semanas com alta de 2% caem de 36 para 26 na gasolina e de 75 para 50 no etanol.

Depois de cada alta, comparo cada posto visitado com a última visita dele nas 4 semanas anteriores. Como esse resultado pode parecer alto por qualquer motivo, calculei a mesma conta em semanas calmas (índice variou menos de 0,5%) para ter uma referência.

Limites que ficaram: a alta é medida com os mesmos postos que depois aparecem subindo, então a semana 0 tem uma parte circular. A coleta é semanal, então não dá para ver atraso de dias. E não tenho o preço da distribuidora, só o da bomba: a pergunta fica "quantos postos já estão acima" e não "quanto tempo depois do aumento do custo".

## Margem até 2020 (pergunta e)

O `e_margem.csv` continua sendo gerado, mas fica fora do README e do painel. A série de preço de compra acaba em agosto de 2020 e não diz nada sobre o posto de hoje.

## Reprodução

Semente fixa (20261214). Mesmo assim, a primeira comparação entre duas rodadas deu diferença no 16º dígito de uma coluna: o DuckDB soma em paralelo e a ordem das somas muda. Fixei a conexão da análise em uma thread, e três rodadas do zero passaram a gerar arquivos idênticos byte a byte.
