# Pump prices in Campinas

[Português](README.md) · English

In the same neighborhood and the same week, unbranded ("bandeira branca") gas stations in Campinas, Brazil, charged on average **R$ 0.22 less** per liter of regular gasoline than branded stations (95% interval: R$ 0.19 to R$ 0.29 less). The data is the weekly price survey of ANP, the federal oil and fuel agency, from 31/12/2018 to 30/11/2026: 174 stations and 399 survey weeks. Over the same period, ethanol cost at most 70% of the gasoline price in 263 of 399 weeks.

Dashboard (Portuguese): https://carvalhoo3.github.io/preco-combustiveis-campinas/painel.html

This repository started as a SQLite analysis of Campinas and nearby cities. This version rebuilds it as a pipeline: it downloads the ANP files every week, models them with dbt and tests the data before any number goes out.

## Data path

```
ANP: half-year and monthly CSV files (gov.br)
   │  baixar.py  (Python: download, check, standardize)
   ▼
dados/parquet/*.parquet
   │  dbt build  (local DuckDB, or MotherDuck when a token exists)
   ▼
staging ─► intermediate ─► marts      + dbt tests
   │  analise.py  (queries in sql/ + numpy bootstrap)
   ▼
resultados/*.csv  and  resultados/numeros.json
   │  painel.py  (painel_modelo.html + aggregated data)
   ▼
painel.html on GitHub Pages, dbt docs under /docs

GitHub Actions: every Tuesday it fetches new files, runs dbt build and publishes the site.
On pull requests, the same dbt project runs on synthetic data.
```

## What the data answers

**a) Do unbranded stations charge less?** I only compare stations in the same neighborhood, week and product: 855 neighborhood-week pairs for gasoline over 322 weeks. Unbranded stations were R$ 0.22 cheaper (4.3%) and the cheaper side in 94% of pairs. For the 43 stations that switched between unbranded and branded, a station and week fixed-effects model gives R$ 0.11 less while unbranded (interval R$ 0.05 to R$ 0.17, p < 0.001, standard errors clustered by station).

**b) How often was ethanol worth it?** In 263 of 399 weeks (66%) average ethanol cost 70% or less of average gasoline. By year it ranges from 3 of 52 weeks (2021) to 51 of 51 (2024).

**c) Are some neighborhoods pricier?** Only 14 neighborhoods have regular coverage. Six have fewer than 4 stations and get no reading. Among the other 8, none sits above the city with an interval clear of zero. For gasoline, 4 come out below, with 4 to 6 stations each. That is 16 tests at once (the 8 neighborhoods for gasoline and ethanol), so I applied the Holm correction for multiple comparisons: one of them stays below for both fuels (adjusted p of at most 0.016), but with so few stations the neighborhood cannot be told apart from the stations ANP happened to visit there. So I do not name neighborhoods, and the repository files use a code for each one. What holds is the ranking: Spearman correlation between 2019 to 2022 and 2023 to 2026 is 0.85 for gasoline (interval 0.55 to 0.97) and 0.60 for ethanol.

**d) When prices rise, how many stations follow?** In weeks when the city index rose 2% or more, 82% of visited gasoline stations already charged more than at their previous visit (interval 71% to 92%), against 11% in calm weeks. This only counts stations raising prices in the week of the rise. It does not measure delay in days (the survey is weekly) or relative to the distributor's cost (not published after 2020), and week 0 is partly circular: the rise is detected with the same stations that then show up as rising.

## One query from the pipeline

`sql/05_media_semanal_cidade.sql` uses a CTE and `LAG` over the weekly city average, flagging whether the previous week really exists so the survey gap from late August to October 2020 does not become a fake rise. The full query is in the [Portuguese README](README.md#uma-consulta-do-pipeline).

## dbt tests

`unique` and `not_null` on each model's grain key, `accepted_values` on product and brand type, a custom generic `preco_plausivel` price range test, singular tests (clean CNPJ, minimum stations per neighborhood, margin only while purchase prices were published, freshness of the latest survey date) and a warn-only check listing diesel outliers.

## Decisions I made

The simple weekly average misled me: ANP rotates its sample, so the average rose when pricier stations entered. I replaced it with a station and week fixed-effects index, and gasoline weeks with a 2% rise dropped from 36 to 26. I first used 8-week blocks in the bootstrap; the weekly gasoline gap between unbranded and branded has autocorrelation 0.46 at one week and still 0.45 at 13 weeks, so the main interval now uses 26-week blocks, with 1, 4, 8 and 13 kept as a sensitivity check. Diesel is out of the marts: 7.9% of its observations since 2023 sit more than 25% above the monthly median and I could not explain why. Details in [DECISOES.md](DECISOES.md).

## Limits

ANP surveys a sample that shrank to about half the stations per week from 2023 on, with no survey from late August to October 2020. Most neighborhoods have a single station. The 70% rule is an average yield. These are same-place, same-week price comparisons; they do not say why unbranded stations charge less. No station is identified by name or tax ID.

## Source and license

[Série Histórica de Preços de Combustíveis](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/serie-historica-de-precos-de-combustiveis), ANP. The dataset page carries no license of its own for the data, and the generic gov.br footer says the site content is under Creative Commons Attribution-NoDerivs 3.0 Unported. So the project relies on [Decree 8.777/2016](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm): federal open data, free to use with attribution. The code is under the [MIT license](LICENSE).

## Run it

```
python -m venv .venv
.venv\Scripts\activate            (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
python -I baixar.py
cd dbt
dbt build --profiles-dir .
cd ..
python -I analise.py
python -I painel.py
```

## Next steps

Connect MotherDuck through an Actions secret, use Petrobras price-change dates as the trigger for question d, extend to the other cities in the region and investigate diesel.
