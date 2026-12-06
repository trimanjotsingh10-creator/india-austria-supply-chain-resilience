# Consolidated OECD supplier-area dataset

File: `data/final/India_Austria_Supply_Chain_Analysis.csv`

## Grain and scope

Each row represents one **year × purchasing country × purchasing industry ×
OECD supplier area**. The table covers India and Austria, years 2020–2024, and
industries C21, C26, C27, C28 and C29. It has 4,800 rows in the currently
published local output. Supplier areas remain distinct; area codes are not
assumed to be sovereign countries.

## Columns

| Column | Meaning |
| --- | --- |
| `year` | Reference year, 2020–2024. |
| `reporter_country` | Purchasing country: India or Austria. |
| `industry_code` | OECD activity code for the purchasing industry: C21, C26, C27, C28 or C29. |
| `industry_name` | OECD activity description for `industry_code`. |
| `supplier_code` | OECD area code for the supplier rows aggregated to that area. The code may denote a country or another OECD area. |
| `supplier_name_or_area` | OECD workbook label for the supplier area; ROW is explicitly labelled as an aggregate. |
| `intermediate_input_value_mn_usd` | Value of the supplier area's intermediate inputs used by the purchasing industry, in current USD millions. |
| `total_industry_inputs_mn_usd` | Total intermediate inputs for the year, purchasing country and industry, in current USD millions. Repeated on every supplier row in that group; **non-additive**. |
| `supplier_share_of_total_inputs_pct` | Supplier value divided by total industry inputs, multiplied by 100. Summing across supplier rows within a group gives 100%, subject to numerical precision. |
| `domestic_or_foreign` | `domestic` when supplier area is the reporter's own country; otherwise `foreign`. ROW is foreign. |
| `foreign_input_share_of_total_pct` | Supplier-row contribution to total foreign inputs as a percentage of total industry inputs. Domestic rows are zero; foreign supplier rows, including ROW, contribute their value divided by total industry inputs. Summing within a group gives the group's foreign-input share. |
| `supplier_share_of_identified_foreign_inputs_pct` | Supplier value divided by total identified foreign supplier-area inputs, excluding domestic suppliers and ROW, multiplied by 100. Blank for domestic and ROW rows because the measure does not apply. Identified foreign supplier shares sum to 100% within a group. |
| `is_row_aggregate` | Boolean flag: true for the ROW aggregate row; false for other supplier areas. ROW is not an individual country. |
| `source` | Relative path to the annual OECD raw matrix used for the row, normally `data/raw/OECD_ICIO/<year>_SML.csv`. |
| `source_edition` | OECD ICIO source edition, recorded as `OECD ICIO 2026 SML`. |
| `value_unit` | Unit label: `current USD millions (nominal)`. |

## Interpretation and aggregation cautions

The monetary unit is current USD millions. Year-to-year comparisons are
nominal and are not inflation- or exchange-rate-adjusted. These are ICIO
intermediate-input accounting flows, not customs imports or exports.

The total-input denominator repeats across supplier rows and must not be summed.
To recover total industry inputs, sum `intermediate_input_value_mn_usd` within
the year/reporter/industry group. Supplier shares use the denominator named in
their definitions. Domestic suppliers and ROW are excluded from the identified
foreign supplier share denominator; ROW is included in total foreign inputs.

Missing values are not imputed as zero. A blank identified-foreign share on a
domestic or ROW row is structurally not applicable, not a missing input value.
