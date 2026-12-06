# OECD ICIO analysis methodology

## Source and units

The analysis uses the OECD 2026 edition small Inter-Country Input-Output (ICIO)
tables for 2020–2024 in `data/raw/OECD_ICIO/`. The accompanying
`ReadMe_ICIO_small.xlsx` workbook identifies the structure, areas, and activities
and states that monetary values are **current USD, millions**. Values are kept
in those units. Cross-year comparisons are **nominal** and are not adjusted for
inflation or exchange-rate changes.

## Industry and geography mappings

Country codes are matched to the OECD workbook: `IND` is India and `AUT` is
Austria. The selected OECD ISIC Rev. 4 activities and official descriptions are:

| Code | OECD activity description |
| --- | --- |
| C21 | Manufacture of basic pharmaceutical products and pharmaceutical preparations |
| C26 | Manufacture of computer, electronic and optical products |
| C27 | Manufacture of electrical equipment |
| C28 | Manufacture of machinery and equipment n.e.c. |
| C29 | Manufacture of motor vehicles, trailers and semi-trailers |

ICIO supplier rows are identified by area/activity code; purchasing industries
are columns. The OECD area list includes countries and other identified areas,
such as “unspecified” regions, “Other Europe,” and “Other Oceania.” Consequently,
the concentration calculations aggregate by the OECD supplier-area code. The
term **identified foreign supplier-code** is used so those non-country area
codes are not described as sovereign countries. Domestic means the purchasing
country's own supplier rows. Foreign includes every other identified supplier
area plus ROW.

Some OECD area and activity identifiers contain underscores. The analysis maps
supplier rows against the workbook's area and activity codes instead of treating
the first underscore-delimited token as the complete area code.

## Input totals and shares

For each purchasing-industry column, totals are summed over all OECD supplier
area/activity rows, including ROW. The workbook's non-supplier rows (`TLS`,
`VA`, and `OUT`) are excluded.

- Domestic inputs = sum of supplier rows with the purchaser's country code.
- Foreign inputs = total intermediate inputs − domestic inputs. This includes
  identified foreign supplier codes and ROW.
- Domestic share = domestic inputs / total intermediate inputs × 100.
- Foreign share = foreign inputs / total intermediate inputs × 100.
- ROW share of foreign inputs = ROW inputs / total foreign inputs × 100.

The analysis validates that domestic and foreign shares sum to 100%, and that
identified foreign supplier-code inputs plus ROW equal total foreign inputs.

## Supplier concentration

The **primary HHI** is the sum of squared shares for identified foreign
supplier-area codes. Domestic suppliers and ROW are excluded. Its denominator
is the total input value from identified foreign supplier codes, excluding both
domestic inputs and ROW. The largest identified foreign supplier share uses
that same denominator.

A separately labeled sensitivity measure, the **ROW-inclusive foreign HHI**,
includes ROW as one supplier bucket and uses all foreign inputs (identified
foreign supplier codes plus ROW) as its denominator. ROW is a residual aggregate,
not a single country, so this sensitivity measure is not the primary
country-level concentration estimate. The two HHI measures are not directly
interchangeable.

## Bilateral ICIO intermediate-input flows

Each bilateral flow is a matrix value from the supplier area's industry row to
the purchaser country's industry column. The analysis calls these
**bilateral ICIO intermediate-input flows**. They measure intermediate input
transactions in the ICIO accounts; they are not customs trade values, shipment
values, or a complete measure of bilateral trade.

The five selected activities in both directions produce a 5 × 5 matrix for
2024. Same-sector links are the diagonal pairs; cross-sector flows are the
off-diagonal pairs. A separate five-year table preserves the existing eight
selected same-sector relationships: C26, C27, C28, and C29 in both directions.
Those eight links are selected relationships, not the full bilateral network.

## Validation and outputs

Run `notebooks/2. OECD_ICIO_Methodological_Validation.ipynb` from the project
root (or run `python src/icio_analysis.py`). The pipeline validates source
country/activity mappings, selected-column missing values, duplicate supplier
identifiers, expected supplier-area/activity row coverage, nonnegative values,
share reconciliation, and the foreign-input/ROW identity.

The pipeline regenerates:

- `data/processed/ICIO_Supplier_Concentration_2020_2024.csv` — four selected
  country/activity series (C21 and C26), 2020–2024.
- `data/processed/ICIO_Expanded_Industry_Trends_2020_2024.csv` — five selected
  activities for India and Austria, 2020–2024.
- `data/processed/ICIO_Validation_2020_2024.csv` — one row per automated check,
  with status, observed result, expected result, and detail.

All source data remain in `data/raw/` and are read-only inputs to the pipeline.
