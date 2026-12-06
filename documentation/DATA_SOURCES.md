# Data sources and reuse notes

## Integrated source: OECD ICIO

**Status:** Integrated into the existing Python pipeline.

The analysis uses the OECD 2026 edition Small Inter-Country Input-Output
(ICIO) tables for 2020–2024. Required local inputs are the five annual SML CSV
matrices and `ReadMe_ICIO_small.xlsx`; the local source bundle also contains an
OECD annex PDF. The annual tables provide the supplier-area/activity rows and
purchasing-industry columns used by the analysis. The workbook supplies area
and activity mappings and identifies the monetary unit as current USD millions.

- Official dataset page: [OECD Inter-Country Input-Output Tables](https://www.oecd.org/en/data/datasets/inter-country-input-output-tables.html)
- Local input directory: `data/raw/OECD_ICIO/` (excluded from Git)
- Attribution: cite the applicable OECD dataset citation and edition, with the
  source URL and access date.
- Reuse: OECD terms generally allow reuse and redistribution with attribution,
  but dataset metadata may specify additional restrictions or third-party
  ownership. Check the applicable metadata before redistribution. The project’s
  MIT code license does not grant rights to these data.

## Present locally but not integrated

The following files exist in the working project but are not read by the OECD
pipeline. They are excluded from Git, have not been harmonised with ICIO, and
must not be treated as validated inputs to the current results.

### UN Comtrade

- Local file: `UNComtrade-trade-statistics-official-CAHS-20261204-1342.csv`
- Official source: [UN Comtrade](https://comtradeplus.un.org/)
- Description: a local UN Comtrade export containing trade records and
  observation metadata. Inspection found 213 rows for India (`IND`), annual
  period 2025, imports, classification H6, and `cmdCode=TOTAL` (all
  commodities); partner rows include World and individual partner codes. This
  is not HS6 product detail and does not cover the 2020–2024 study period.
- Attribution/reuse: cite UN Comtrade and the exact extract/query. UN Comtrade
  has a separate use and re-dissemination policy, distinguishing analytical
  outputs from redistribution of source records. See the [UN Statistics
  Division policy notice](https://unstats.un.org/unsd/trade/ITSB-newsletter%20MarJun2014v3.pdf)
  and verify the current policy and any applicable subscription terms before
  republishing observations. This project does not claim permission to
  redistribute the raw extract.

### Eurostat Comext

- Local file: `data/raw/Eurostat_Comext/full_202352.dat`
- Official source: [Eurostat International Trade in Goods database / Comext](https://ec.europa.eu/eurostat/web/international-trade-in-goods/database)
- Description: a detailed annual 2023 Comext product file. `202352` denotes
  the annual January–December period. It contains EU Member State reporter
  records, including Austria, with product, partner, flow, value and quantity
  fields. The project has not integrated this extract or verified its complete
  release lineage.
- Attribution/reuse: Eurostat reuse is generally allowed with source
  acknowledgement, subject to dataset-specific and third-party exceptions.
  Confirm those exceptions for the applicable file before redistribution.

### World Bank World Development Indicators (WDI)

- Local files: the WDI `*_Data.csv` export and its associated
  `*_Series - Metadata.csv` file in `data/raw/World_Bank/`.
- Official source: [World Development Indicators](https://datatopics.worldbank.org/world-development-indicators/)
- Description: a selected-indicator DataBank extract with six indicators and
  annual columns for 2015–2025; the data export includes preamble rows that
  must be skipped when parsing. The associated metadata export also has a
  preamble before its indicator metadata table. This is not an integrated
  project dataset.
- Attribution/reuse: WDI data are generally available under CC BY 4.0 unless
  indicator metadata says otherwise. Some indicators have third-party terms;
  check the terms and metadata for every selected indicator before
  redistribution.

### UNCTAD

- Local file: `US.FdiFlowsStock_20261204_142238.csv`
- Official source: [UNCTAD Data Hub](https://unctadstat.unctad.org/EN/)
- Description: a small extract with rows for Austria and India and annual
  2015–2025 fields labeled as millions of US dollars at current prices, with
  footnote and missing-value columns. Its filename identifies an FDI
  flows/stock series export. It is not integrated into this project’s
  analysis.
- Attribution/reuse: the UNCTAD Data Hub states that its data and metadata may
  be copied and further distributed when the Hub is cited as the source.
  Confirm that this particular extract comes from that Hub and check any
  dataset-specific terms before redistribution.

## Raw-data acquisition and public repository policy

Raw files are intentionally not published in this repository. Obtain the
OECD inputs from the official OECD dataset page and place them under
`data/raw/OECD_ICIO/` using the filenames in the README. Obtain any future
source extracts from their official providers, preserve their original files,
record the retrieval date, query/edition, and attribution, and check the
applicable reuse terms before use. No API keys or credentials are required by
the current OECD-only pipeline.

Third-party dataset terms apply independently of the MIT license for original
project code. Attribution does not by itself establish permission to
redistribute a dataset.
