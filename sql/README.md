# SQL analysis

This directory contains the DuckDB schema and analytical queries used by the project.

## Files

- `schema.sql` — defines the SQL tables used by the analysis.
- `analysis_queries.sql` — analytical queries for supplier concentration, foreign input dependence, country comparison and industry-level rankings.

## Run

From the repository root, install the Python dependencies and execute:

```bash
pip install -r requirements.txt
python src/run_sql_analysis.py
```

The runner expects the consolidated dataset at `data/final/India_Austria_Supply_Chain_Analysis.csv`. Review the source code and query comments for calculation details and interpretation limits.

The generated SQL result CSVs are not currently committed to this repository; run the script to generate them locally.
