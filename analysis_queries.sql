-- Each named block is executed by src/run_sql_analysis.py and written to the
-- matching CSV under output/sql/. Do not sum total_industry_inputs_mn_usd: it
-- repeats on every supplier row. Share fields are stored as percentages.

-- name: foreign_input_dependency
-- Question: How much of each industry's inputs are foreign, including ROW?
-- CASE classifies the observed share descriptively; it is not a self-sufficiency measure.
WITH group_inputs AS (
    SELECT
        year,
        reporter_country,
        industry_code,
        MAX(industry_name) AS industry_name,
        MAX(total_industry_inputs_mn_usd) AS total_industry_inputs_mn_usd,
        SUM(CASE WHEN domestic_or_foreign = 'domestic'
                 THEN supplier_share_of_total_inputs_pct ELSE 0 END)
            AS domestic_input_share_pct,
        SUM(CASE WHEN domestic_or_foreign = 'foreign'
                 THEN foreign_input_share_of_total_pct ELSE 0 END)
            AS foreign_input_share_including_row_pct,
        SUM(CASE WHEN is_row_aggregate
                 THEN foreign_input_share_of_total_pct ELSE 0 END)
            AS row_share_of_total_inputs_pct,
        COUNT(*) AS supplier_area_count
    FROM supply_chain_analysis
    GROUP BY year, reporter_country, industry_code
    HAVING COUNT(*) = 96
)
SELECT
    year,
    reporter_country,
    industry_code,
    industry_name,
    total_industry_inputs_mn_usd,
    domestic_input_share_pct,
    foreign_input_share_including_row_pct,
    row_share_of_total_inputs_pct,
    supplier_area_count,
    CASE
        WHEN foreign_input_share_including_row_pct < 25 THEN 'lower foreign-input share (<25%)'
        WHEN foreign_input_share_including_row_pct < 50 THEN 'mid-range foreign-input share (25%–<50%)'
        ELSE 'higher foreign-input share (>=50%)'
    END AS foreign_input_share_class
FROM group_inputs
ORDER BY reporter_country, industry_code, year;

-- name: supplier_concentration_trends
-- Question: How did identified-foreign supplier HHI move year to year?
-- The stored supplier shares are percent values; divide by 100 before squaring.
-- Domestic suppliers and ROW are excluded from the primary HHI.
WITH yearly_hhi AS (
    SELECT
        year,
        reporter_country,
        industry_code,
        MAX(industry_name) AS industry_name,
        SUM(POWER(supplier_share_of_identified_foreign_inputs_pct / 100.0, 2))
            AS identified_foreign_supplier_hhi_0_1,
        COUNT(*) AS identified_foreign_supplier_area_count
    FROM supply_chain_analysis
    WHERE domestic_or_foreign = 'foreign'
      AND is_row_aggregate = FALSE
      AND supplier_share_of_identified_foreign_inputs_pct IS NOT NULL
    GROUP BY year, reporter_country, industry_code
),
with_lag AS (
    SELECT
        *,
        RANK() OVER (
            PARTITION BY year, reporter_country
            ORDER BY identified_foreign_supplier_hhi_0_1 DESC
        ) AS hhi_rank_within_reporter_year,
        LAG(identified_foreign_supplier_hhi_0_1) OVER (
            PARTITION BY reporter_country, industry_code ORDER BY year
        ) AS previous_year_hhi_0_1
    FROM yearly_hhi
)
SELECT
    year,
    reporter_country,
    industry_code,
    industry_name,
    identified_foreign_supplier_hhi_0_1,
    identified_foreign_supplier_hhi_0_1 * 10000 AS identified_foreign_supplier_hhi_0_10000,
    identified_foreign_supplier_area_count,
    hhi_rank_within_reporter_year,
    previous_year_hhi_0_1,
    identified_foreign_supplier_hhi_0_1 - previous_year_hhi_0_1
        AS yoy_hhi_change_0_1,
    CASE
        WHEN previous_year_hhi_0_1 IS NULL THEN 'baseline year'
        WHEN identified_foreign_supplier_hhi_0_1 > previous_year_hhi_0_1 THEN 'increased'
        WHEN identified_foreign_supplier_hhi_0_1 < previous_year_hhi_0_1 THEN 'decreased'
        ELSE 'unchanged'
    END AS yoy_concentration_direction
FROM with_lag
ORDER BY reporter_country, industry_code, year;

-- name: concentration_change_2020_2024
-- Question: Which reporter-industry combinations saw rising or falling HHI?
WITH yearly_hhi AS (
    SELECT
        year,
        reporter_country,
        industry_code,
        MAX(industry_name) AS industry_name,
        SUM(POWER(supplier_share_of_identified_foreign_inputs_pct / 100.0, 2))
            AS identified_foreign_supplier_hhi_0_1
    FROM supply_chain_analysis
    WHERE domestic_or_foreign = 'foreign'
      AND is_row_aggregate = FALSE
      AND supplier_share_of_identified_foreign_inputs_pct IS NOT NULL
    GROUP BY year, reporter_country, industry_code
),
period_change AS (
    SELECT
        reporter_country,
        industry_code,
        MAX(industry_name) AS industry_name,
        MAX(CASE WHEN year = 2020 THEN identified_foreign_supplier_hhi_0_1 END)
            AS hhi_2020_0_1,
        MAX(CASE WHEN year = 2024 THEN identified_foreign_supplier_hhi_0_1 END)
            AS hhi_2024_0_1,
        COUNT(DISTINCT year) AS observed_years
    FROM yearly_hhi
    GROUP BY reporter_country, industry_code
    HAVING COUNT(DISTINCT year) = 5
)
SELECT
    reporter_country,
    industry_code,
    industry_name,
    hhi_2020_0_1,
    hhi_2024_0_1,
    hhi_2024_0_1 - hhi_2020_0_1 AS hhi_change_2020_2024_0_1,
    (hhi_2024_0_1 - hhi_2020_0_1) * 10000 AS hhi_change_2020_2024_0_10000,
    CASE
        WHEN hhi_2024_0_1 > hhi_2020_0_1 THEN 'increased concentration'
        WHEN hhi_2024_0_1 < hhi_2020_0_1 THEN 'decreased concentration'
        ELSE 'unchanged concentration'
    END AS concentration_direction,
    RANK() OVER (
        PARTITION BY reporter_country
        ORDER BY hhi_2024_0_1 - hhi_2020_0_1 DESC
    ) AS change_rank_within_reporter
FROM period_change
ORDER BY reporter_country, change_rank_within_reporter, industry_code;

-- name: reporter_concentration_comparison
-- Question: How do India and Austria compare in foreign input shares and HHI?
-- This joins group-level input composition to supplier-level HHI by common keys.
WITH input_mix AS (
    SELECT
        year,
        reporter_country,
        industry_code,
        MAX(industry_name) AS industry_name,
        MAX(total_industry_inputs_mn_usd) AS total_industry_inputs_mn_usd,
        SUM(CASE WHEN domestic_or_foreign = 'domestic'
                 THEN supplier_share_of_total_inputs_pct ELSE 0 END)
            AS domestic_input_share_pct,
        SUM(CASE WHEN domestic_or_foreign = 'foreign'
                 THEN foreign_input_share_of_total_pct ELSE 0 END)
            AS foreign_input_share_including_row_pct
    FROM supply_chain_analysis
    GROUP BY year, reporter_country, industry_code
),
supplier_hhi AS (
    SELECT
        year,
        reporter_country,
        industry_code,
        SUM(POWER(supplier_share_of_identified_foreign_inputs_pct / 100.0, 2))
            AS identified_foreign_supplier_hhi_0_1
    FROM supply_chain_analysis
    WHERE domestic_or_foreign = 'foreign'
      AND is_row_aggregate = FALSE
      AND supplier_share_of_identified_foreign_inputs_pct IS NOT NULL
    GROUP BY year, reporter_country, industry_code
),
reporter_metrics AS (
    SELECT
        mix.year,
        mix.reporter_country,
        mix.industry_code,
        mix.industry_name,
        mix.total_industry_inputs_mn_usd,
        mix.domestic_input_share_pct,
        mix.foreign_input_share_including_row_pct,
        hhi.identified_foreign_supplier_hhi_0_1
    FROM input_mix AS mix
    JOIN supplier_hhi AS hhi
      ON mix.year = hhi.year
     AND mix.reporter_country = hhi.reporter_country
     AND mix.industry_code = hhi.industry_code
)
SELECT
    india.year,
    india.industry_code,
    india.industry_name,
    india.total_industry_inputs_mn_usd AS india_total_inputs_mn_usd,
    austria.total_industry_inputs_mn_usd AS austria_total_inputs_mn_usd,
    india.domestic_input_share_pct AS india_domestic_input_share_pct,
    austria.domestic_input_share_pct AS austria_domestic_input_share_pct,
    india.foreign_input_share_including_row_pct AS india_foreign_input_share_including_row_pct,
    austria.foreign_input_share_including_row_pct AS austria_foreign_input_share_including_row_pct,
    india.identified_foreign_supplier_hhi_0_1 AS india_identified_foreign_hhi_0_1,
    austria.identified_foreign_supplier_hhi_0_1 AS austria_identified_foreign_hhi_0_1,
    india.identified_foreign_supplier_hhi_0_1 - austria.identified_foreign_supplier_hhi_0_1
        AS india_minus_austria_hhi_0_1
FROM reporter_metrics AS india
JOIN reporter_metrics AS austria
  ON india.year = austria.year
 AND india.industry_code = austria.industry_code
WHERE india.reporter_country = 'India'
  AND austria.reporter_country = 'Austria'
ORDER BY india.industry_code, india.year;

-- name: top3_identified_foreign_suppliers
-- Question: Who are the top three identified foreign supplier areas in each group?
-- Supplier-area shares are not supplier-industry flows. ROW and domestic rows are excluded.
WITH group_metrics AS (
    SELECT
        year,
        reporter_country,
        industry_code,
        MAX(industry_name) AS industry_name,
        MAX(total_industry_inputs_mn_usd) AS total_industry_inputs_mn_usd,
        SUM(CASE WHEN domestic_or_foreign = 'foreign'
                 THEN foreign_input_share_of_total_pct ELSE 0 END)
            AS foreign_input_share_including_row_pct
    FROM supply_chain_analysis
    GROUP BY year, reporter_country, industry_code
),
identified_suppliers AS (
    SELECT
        year,
        reporter_country,
        industry_code,
        supplier_code,
        supplier_name_or_area,
        intermediate_input_value_mn_usd,
        supplier_share_of_identified_foreign_inputs_pct
    FROM supply_chain_analysis
    WHERE domestic_or_foreign = 'foreign'
      AND is_row_aggregate = FALSE
      AND supplier_share_of_identified_foreign_inputs_pct IS NOT NULL
),
ranked_suppliers AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY year, reporter_country, industry_code
            ORDER BY supplier_share_of_identified_foreign_inputs_pct DESC, supplier_code
        ) AS supplier_row_number,
        RANK() OVER (
            PARTITION BY year, reporter_country, industry_code
            ORDER BY supplier_share_of_identified_foreign_inputs_pct DESC
        ) AS supplier_rank_with_ties,
        SUM(supplier_share_of_identified_foreign_inputs_pct) OVER (
            PARTITION BY year, reporter_country, industry_code
            ORDER BY supplier_share_of_identified_foreign_inputs_pct DESC, supplier_code
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cumulative_identified_foreign_share_top_to_current_pct
    FROM identified_suppliers
)
SELECT
    ranked.year,
    ranked.reporter_country,
    ranked.industry_code,
    metrics.industry_name,
    ranked.supplier_row_number AS supplier_position,
    ranked.supplier_rank_with_ties,
    ranked.supplier_code,
    ranked.supplier_name_or_area,
    ranked.intermediate_input_value_mn_usd,
    ranked.supplier_share_of_identified_foreign_inputs_pct,
    ranked.cumulative_identified_foreign_share_top_to_current_pct,
    metrics.foreign_input_share_including_row_pct,
    metrics.total_industry_inputs_mn_usd
FROM ranked_suppliers AS ranked
JOIN group_metrics AS metrics
  ON ranked.year = metrics.year
 AND ranked.reporter_country = metrics.reporter_country
 AND ranked.industry_code = metrics.industry_code
WHERE ranked.supplier_row_number <= 3
ORDER BY ranked.reporter_country, ranked.industry_code, ranked.year, supplier_position;

-- name: concentration_2024_industry_ranking
-- Question: Which industries had the highest identified-foreign supplier HHI in 2024?
WITH hhi_2024 AS (
    SELECT
        reporter_country,
        industry_code,
        MAX(industry_name) AS industry_name,
        SUM(POWER(supplier_share_of_identified_foreign_inputs_pct / 100.0, 2))
            AS identified_foreign_supplier_hhi_0_1
    FROM supply_chain_analysis
    WHERE year = 2024
      AND domestic_or_foreign = 'foreign'
      AND is_row_aggregate = FALSE
      AND supplier_share_of_identified_foreign_inputs_pct IS NOT NULL
    GROUP BY reporter_country, industry_code
)
SELECT
    reporter_country,
    industry_code,
    industry_name,
    identified_foreign_supplier_hhi_0_1,
    identified_foreign_supplier_hhi_0_1 * 10000
        AS identified_foreign_supplier_hhi_0_10000,
    RANK() OVER (
        PARTITION BY reporter_country
        ORDER BY identified_foreign_supplier_hhi_0_1 DESC
    ) AS industry_hhi_rank_within_reporter
FROM hhi_2024
ORDER BY reporter_country, industry_hhi_rank_within_reporter, industry_code;
