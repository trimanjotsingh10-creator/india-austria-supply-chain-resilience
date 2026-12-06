# OECD ICIO reproducibility guide

## Scope and source files

The reproducibility runner rebuilds the four OECD ICIO analysis outputs using
the 2020–2024 annual SML matrices in `data/raw/OECD_ICIO/` and the accompanying
`ReadMe_ICIO_small.xlsx` mappings. It uses no external APIs or other datasets.
Raw files are read-only inputs.

All monetary values are **current USD millions**. Comparisons across years are
nominal and are not adjusted for inflation or exchange-rate movements. ICIO
intermediate-input flows describe input-output accounting relationships; they
are not customs import values.

## Reproducible command

From the project root, using the existing virtual environment:

```bash
./.venv/bin/python src/final_supplier_analysis.py
```

The OECD and notebook dependencies in `requirements.txt` are unpinned; DuckDB
is pinned for the SQL workflow. The OECD run has been verified with the
project's existing `.venv`; a fresh environment may resolve different versions
for the unpinned dependencies.

The script creates a unique run directory under
`output/oecd_reproducibility_staging/` and writes these four files there:

- `ICIO_Supplier_Concentration_2020_2024.csv`
- `ICIO_Expanded_Industry_Trends_2020_2024.csv`
- `ICIO_Validation_2020_2024.csv`
- `India_Austria_Supply_Chain_Analysis.csv`

The command does not replace files in `data/processed/` or `data/final/`.
Each run uses a new timestamped directory. The optional `--project-root` and
`--staging-root` arguments support execution from another working directory or
to a different staging parent. A destination file that already exists is an
error; the pipeline does not overwrite it.

## Validation and output publication

The existing source validation runs before the three processed CSVs are
written. The runner requires the existing **134 validation checks** to be
present and pass. It then builds and validates the supplier-area table before
writing that fourth CSV. A failed validation raises an error and the run must
not be treated as a completed reproducibility result. Outputs remain in the
staging run for inspection; promotion into `data/processed/` or `data/final/`
is a separate manual action.

Final-table checks cover the 2020–2024 years, both reporters and all five
industries; the expected 96 OECD supplier areas per purchasing-industry group;
unique row keys; missing and negative inputs; area mappings; amount and share
reconciliation; and consistency with the validated expanded-industry results.

## Supplier-area aggregation and denominators

The final table has one row per year × purchasing country × purchasing
industry × OECD supplier area. For each purchasing-industry column, values
from all supplier activity rows are summed within an OECD supplier area. This
preserves the OECD area distinction while aggregating supplier industries.
OECD areas that are not individual countries retain their area labels.

- `supplier_share_of_total_inputs_pct` is supplier-area input value divided
  by total purchasing-industry inputs.
- `foreign_input_share_of_total_pct` is the supplier row's contribution to
  total foreign inputs as a share of all industry inputs: zero for a domestic
  row, and supplier-area value divided by total inputs for every foreign row,
  including ROW. Summing this field within an industry group gives the total
  foreign-input share.
- `supplier_share_of_identified_foreign_inputs_pct` uses identified foreign
  supplier areas as its denominator. It excludes both the domestic area and
  ROW. It is intentionally blank for domestic and ROW rows because the measure
  does not apply to them.
- `total_industry_inputs_mn_usd` is repeated as a denominator on supplier
  rows. It is **non-additive**; sum `intermediate_input_value_mn_usd` to recover
  total inputs.
- ROW is included in total foreign inputs, flagged with `is_row_aggregate`,
  and labelled as an aggregate. It is not an individual foreign country.

No missing observation is filled with zero. Zero-valued inputs are retained
only where represented as zero in the source matrix.

## Existing bilateral analysis

`icio_analysis.py` also calculates the eight selected same-sector bilateral
links over 2020–2024 and the two-direction 5 × 5 supplier-industry to purchaser-
industry matrix for 2024. These are direct matrix-cell values and are described
as **bilateral ICIO intermediate-input flows**, not customs trade. They are
returned to the validation notebook but are not among the four CSVs generated
by this reproducibility runner.

## Comparing a staged run

Compare the staged files with the current processed/final files before any
manual promotion. Confirm row counts and columns, compare rows using their
natural keys, and allow only the small floating-point differences introduced
by CSV decimal serialization. Do not sum repeated total-input denominator
values across supplier rows.
