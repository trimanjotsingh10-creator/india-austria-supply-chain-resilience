-- DuckDB table for the consolidated OECD ICIO supplier-area dataset.
-- The Python runner loads the repository CSV into this explicit schema.
CREATE OR REPLACE TABLE supply_chain_analysis (
    year INTEGER NOT NULL,
    reporter_country VARCHAR NOT NULL,
    industry_code VARCHAR NOT NULL,
    industry_name VARCHAR NOT NULL,
    supplier_code VARCHAR NOT NULL,
    supplier_name_or_area VARCHAR NOT NULL,
    intermediate_input_value_mn_usd DOUBLE NOT NULL,
    total_industry_inputs_mn_usd DOUBLE NOT NULL,
    supplier_share_of_total_inputs_pct DOUBLE NOT NULL,
    domestic_or_foreign VARCHAR NOT NULL,
    foreign_input_share_of_total_pct DOUBLE NOT NULL,
    supplier_share_of_identified_foreign_inputs_pct DOUBLE,
    is_row_aggregate BOOLEAN NOT NULL,
    source VARCHAR NOT NULL,
    source_edition VARCHAR NOT NULL,
    value_unit VARCHAR NOT NULL
);
