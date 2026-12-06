# Strategic Supply-Chain Resilience and Economic Interdependence

**An Empirical Analysis of Import Dependencies, Industrial Competitiveness and Supply-Chain Diversification**

## Research question

How vulnerable are India and Austria to disruptions in their international supply chains, and to what extent can economic cooperation and supplier diversification improve their resilience?

## Project scope

This project analyses OECD Inter-Country Input-Output (ICIO) intermediate input flows for India and Austria across five industries from 2020 to 2024:

- C21 — Basic pharmaceuticals
- C26 — Computer, electronic and optical products
- C27 — Electrical equipment
- C28 — Machinery and equipment n.e.c.
- C29 — Motor vehicles, trailers and semi-trailers

The analysis examines supplier concentration, foreign input dependence and changes in supplier structure. The ICIO flows are expressed in current USD millions and represent intermediate input relationships; they should not be interpreted as customs import/export statistics.

## Repository structure

- `data/final/` — consolidated analysis dataset
- `data/processed/` — processed OECD ICIO analysis and validation tables
- `src/` — Python analysis and SQL execution scripts
- `sql/` — SQL schema, analytical queries and usage notes
- `notebooks/` — data exploration and methodological validation
- `documentation/` — data sources, methodology, dictionary and reproducibility guide
- `powerbi/` — Power BI report file and opening instructions

## Tools

Python, SQL (DuckDB), Excel and Power BI. The repository includes the analysis scripts, SQL queries, notebooks, processed data and Power BI report.

## Reproducing the analysis

1. Create and activate a Python virtual environment.
2. Install dependencies with `pip install -r requirements.txt`.
3. Obtain the raw OECD ICIO source files as described in `documentation/OECD_Reproducibility_Guide.md`.
4. Run the Python pipeline:

   ```bash
   python src/icio_analysis.py
   python src/final_supplier_analysis.py
   ```

5. Run the SQL analysis:

   ```bash
   python src/run_sql_analysis.py
   ```

Raw source data are not included in this repository. Follow the data-source and reproducibility documentation to obtain them.

## Important interpretation limits

- The analysis covers five selected industries, not the entire economy.
- ICIO intermediate input flows are not equivalent to customs trade flows.
- A high domestic input share does not by itself establish self-sufficiency; a high foreign input share does not automatically establish vulnerability.
- The aggregate Rest of the World (ROW) category is not an individual supplier country.
- Supplier-area classifications and bilateral supplier-industry flows have different levels of aggregation.
- Nominal current-USD values can reflect price and exchange-rate changes as well as changes in quantities.

## Data sources and attribution

The integrated quantitative pipeline is based on OECD ICIO data. Other source datasets considered during project development are documented in `documentation/DATA_SOURCES.md`; they should not be assumed to be integrated into the reported analysis unless explicitly stated there.

## Power BI report

Open `powerbi/Research Report.pbix` using Power BI Desktop. See `powerbi/README.md` for details.

## Author

Trimanjot Singh

See `CITATION.cff` for citation metadata. The MIT license applies to original code in this repository; third-party data and embedded materials remain subject to their respective terms.
