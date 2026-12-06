"""Build all OECD ICIO outputs in a fresh, non-overwriting staging folder."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from icio_analysis import (  # noqa: E402
    ACTIVITIES,
    COUNTRIES,
    YEARS,
    _source_mappings,
    _supplier_area,
    run_analysis,
)


FINAL_FILENAME = "India_Austria_Supply_Chain_Analysis.csv"
EXPECTED_VALIDATION_CHECKS = 134
SHARE_TOLERANCE_PP = 1e-8
VALUE_TOLERANCE_MN_USD = 1e-7


def _assert_close(actual: float, expected: float, *, tolerance: float, label: str) -> None:
    if not np.isclose(actual, expected, rtol=1e-10, atol=tolerance):
        raise AssertionError(f"{label}: actual={actual!r}; expected={expected!r}")


def build_final_supplier_analysis(
    project_root: str | Path,
    output_dir: str | Path,
    expanded_trends: pd.DataFrame,
) -> pd.DataFrame:
    """Aggregate raw supplier industry rows to OECD supplier areas.

    The resulting grain is year × purchasing country × purchasing activity ×
    supplier area. Supplier activities are summed within each supplier area;
    distinct OECD areas, including ROW, remain separate.
    """
    root = Path(project_root).resolve()
    raw_dir = root / "data" / "raw" / "OECD_ICIO"
    destination = Path(output_dir).resolve() / FINAL_FILENAME
    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {destination}")

    area_labels, activity_codes, mapping_checks = _source_mappings(
        raw_dir / "ReadMe_ICIO_small.xlsx"
    )
    failed_mappings = [check for check in mapping_checks if not check["passed"]]
    if failed_mappings:
        raise AssertionError(f"OECD workbook mappings failed: {failed_mappings}")

    industry_columns = [
        f"{country}_{activity}"
        for activity in ACTIVITIES
        for country in COUNTRIES
    ]
    expected_row_ids = {
        f"{area}_{activity}"
        for area in area_labels
        for activity in activity_codes
    }
    rows: list[dict] = []
    group_checks: list[dict] = []

    for year in YEARS:
        source_path = raw_dir / f"{year}_SML.csv"
        source = pd.read_csv(source_path, usecols=["V1"] + industry_columns)
        if source["V1"].duplicated().any():
            raise AssertionError(f"{year}: duplicate source row identifiers")

        supplier_rows = source.loc[
            source["V1"].astype(str).str.contains("_", regex=False)
        ].copy()
        observed_row_ids = set(supplier_rows["V1"].astype(str))
        if observed_row_ids != expected_row_ids:
            raise AssertionError(
                f"{year}: source supplier coverage differs from OECD workbook; "
                f"missing={len(expected_row_ids - observed_row_ids)}, "
                f"unexpected={len(observed_row_ids - expected_row_ids)}"
            )
        if supplier_rows[industry_columns].isna().any().any():
            raise AssertionError(f"{year}: missing selected raw input values")
        if (supplier_rows[industry_columns] < 0).any().any():
            raise AssertionError(f"{year}: negative selected raw input values")

        supplier_rows["supplier_code"] = supplier_rows["V1"].astype(str).map(
            lambda identifier: _supplier_area(
                identifier, set(area_labels), activity_codes
            )
        )
        if supplier_rows["supplier_code"].isna().any():
            raise AssertionError(f"{year}: unmapped OECD supplier identifier")

        inputs_by_area = supplier_rows.groupby("supplier_code", sort=True)[
            industry_columns
        ].sum()
        if set(inputs_by_area.index) != set(area_labels):
            raise AssertionError(f"{year}: supplier-area coverage is incomplete")

        for activity_code, activity_name in ACTIVITIES.items():
            for reporter_code, reporter_name in COUNTRIES.items():
                purchasing_column = f"{reporter_code}_{activity_code}"
                total_inputs = float(inputs_by_area[purchasing_column].sum())
                if total_inputs <= 0:
                    raise AssertionError(
                        f"{year} {purchasing_column}: invalid total-input denominator"
                    )

                domestic_inputs = float(
                    inputs_by_area.loc[reporter_code, purchasing_column]
                )
                row_inputs = float(inputs_by_area.loc["ROW", purchasing_column])
                foreign_inputs = total_inputs - domestic_inputs
                identified_foreign_inputs = foreign_inputs - row_inputs
                if foreign_inputs < 0 or identified_foreign_inputs <= 0:
                    raise AssertionError(
                        f"{year} {purchasing_column}: invalid foreign-input denominator"
                    )

                for supplier_code, supplier_values in inputs_by_area.iterrows():
                    supplier_code = str(supplier_code)
                    value = float(supplier_values[purchasing_column])
                    is_domestic = supplier_code == reporter_code
                    is_row = supplier_code == "ROW"
                    supplier_share = value / total_inputs * 100

                    rows.append({
                        "year": int(year),
                        "reporter_country": reporter_name,
                        "industry_code": activity_code,
                        "industry_name": activity_name,
                        "supplier_code": supplier_code,
                        "supplier_name_or_area": (
                            "Rest of World (aggregate)"
                            if is_row else area_labels[supplier_code]
                        ),
                        "intermediate_input_value_mn_usd": value,
                        # This denominator is intentionally repeated at supplier
                        # grain. It is non-additive; sum supplier values instead.
                        "total_industry_inputs_mn_usd": total_inputs,
                        "supplier_share_of_total_inputs_pct": supplier_share,
                        "domestic_or_foreign": (
                            "domestic" if is_domestic else "foreign"
                        ),
                        # A per-supplier contribution, not a repeated group total.
                        "foreign_input_share_of_total_pct": (
                            0.0 if is_domestic else supplier_share
                        ),
                        "supplier_share_of_identified_foreign_inputs_pct": (
                            value / identified_foreign_inputs * 100
                            if not is_domestic and not is_row else np.nan
                        ),
                        "is_row_aggregate": bool(is_row),
                        "source": source_path.relative_to(root).as_posix(),
                        "source_edition": "OECD ICIO 2026 SML",
                        "value_unit": "current USD millions (nominal)",
                    })

                group_checks.append({
                    "year": int(year),
                    "reporter_code": reporter_code,
                    "reporter_name": reporter_name,
                    "industry_code": activity_code,
                    "total": total_inputs,
                    "domestic": domestic_inputs,
                    "foreign": foreign_inputs,
                    "identified_foreign": identified_foreign_inputs,
                    "row": row_inputs,
                })

    columns = [
        "year", "reporter_country", "industry_code", "industry_name",
        "supplier_code", "supplier_name_or_area",
        "intermediate_input_value_mn_usd", "total_industry_inputs_mn_usd",
        "supplier_share_of_total_inputs_pct", "domestic_or_foreign",
        "foreign_input_share_of_total_pct",
        "supplier_share_of_identified_foreign_inputs_pct",
        "is_row_aggregate", "source", "source_edition", "value_unit",
    ]
    result = pd.DataFrame(rows, columns=columns)
    key = ["year", "reporter_country", "industry_code", "supplier_code"]
    if len(result) != 4800 or result.duplicated(key).any():
        raise AssertionError("Final table has unexpected dimensions or duplicate keys")
    if set(result["year"].unique()) != set(YEARS):
        raise AssertionError("Final table does not cover all expected years")
    if set(result["reporter_country"].unique()) != set(COUNTRIES.values()):
        raise AssertionError("Final table does not cover both reporters")
    if set(result["industry_code"].unique()) != set(ACTIVITIES):
        raise AssertionError("Final table does not cover all selected industries")
    expected_area_count = len(area_labels)
    sizes = result.groupby(key[:3], dropna=False).size()
    if len(sizes) != 50 or not sizes.eq(expected_area_count).all():
        raise AssertionError("Expected 50 groups with complete supplier-area coverage")

    allowed_missing = result["supplier_share_of_identified_foreign_inputs_pct"].isna()
    non_applicable = (
        result["domestic_or_foreign"].eq("domestic")
        | result["is_row_aggregate"]
    )
    if not allowed_missing.equals(non_applicable):
        raise AssertionError(
            "Identified-foreign share is missing outside domestic/ROW rows"
        )
    other_columns = [
        column for column in result.columns
        if column != "supplier_share_of_identified_foreign_inputs_pct"
    ]
    if result[other_columns].isna().any().any():
        raise AssertionError("Unexpected missing value in final supplier table")

    expanded = expanded_trends.set_index(["Year", "Industry"])
    for check in group_checks:
        group = result.loc[
            result["year"].eq(check["year"])
            & result["reporter_country"].eq(check["reporter_name"])
            & result["industry_code"].eq(check["industry_code"])
        ]
        processed_row = expanded.loc[
            (check["year"], f"{check['reporter_code']}_{check['industry_code']}")
        ]
        values = group["intermediate_input_value_mn_usd"]
        _assert_close(
            float(values.sum()), check["total"],
            tolerance=VALUE_TOLERANCE_MN_USD, label="Supplier values vs total"
        )
        _assert_close(
            float(values.loc[group["domestic_or_foreign"].eq("domestic")].sum()),
            float(processed_row["Domestic intermediate inputs (million current USD)"]),
            tolerance=VALUE_TOLERANCE_MN_USD, label="Domestic inputs vs validated output"
        )
        _assert_close(
            float(values.loc[group["domestic_or_foreign"].eq("foreign")].sum()),
            float(processed_row["Foreign intermediate inputs including ROW (million current USD)"]),
            tolerance=VALUE_TOLERANCE_MN_USD, label="Foreign inputs vs validated output"
        )
        if int(group["is_row_aggregate"].sum()) != 1:
            raise AssertionError("Expected exactly one ROW aggregate per group")
        total_share = float(group["supplier_share_of_total_inputs_pct"].sum())
        _assert_close(
            total_share, 100.0, tolerance=SHARE_TOLERANCE_PP,
            label="Supplier shares of total inputs reconcile"
        )
        contribution_share = float(group["foreign_input_share_of_total_pct"].sum())
        expected_foreign_share = float(
            processed_row[
                "Foreign share of total intermediate inputs including ROW (%)"
            ]
        )
        _assert_close(
            contribution_share, expected_foreign_share,
            tolerance=SHARE_TOLERANCE_PP,
            label="Foreign supplier contributions vs validated foreign share"
        )
        identified_share = float(
            group["supplier_share_of_identified_foreign_inputs_pct"].sum()
        )
        _assert_close(
            identified_share, 100.0, tolerance=SHARE_TOLERANCE_PP,
            label="Identified foreign supplier shares reconcile"
        )

    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {destination}")
    result.to_csv(destination, index=False, encoding="utf-8-sig", float_format="%.12g")
    return result


def run_reproducibility_pipeline(
    project_root: str | Path = PROJECT_ROOT,
    staging_root: str | Path | None = None,
) -> tuple[Path, dict[str, pd.DataFrame]]:
    """Write all four OECD outputs to a unique staging run; never replace files."""
    root = Path(project_root).resolve()
    base = (
        Path(staging_root).resolve()
        if staging_root is not None
        else root / "output" / "oecd_reproducibility_staging"
    )
    base.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now(timezone.utc).strftime("run_%Y%m%dT%H%M%S%fZ")
    run_dir = base / run_id
    run_dir.mkdir(parents=False, exist_ok=False)

    results = run_analysis(root, output_dir=run_dir)
    validation = results["validation"]
    if len(validation) != EXPECTED_VALIDATION_CHECKS:
        raise AssertionError(
            f"Expected {EXPECTED_VALIDATION_CHECKS} OECD checks; got {len(validation)}"
        )
    if not validation["status"].eq("PASS").all():
        raise AssertionError("One or more existing OECD validation checks failed")

    final = build_final_supplier_analysis(
        root, run_dir, results["expanded_trends"]
    )
    results["final_supplier_analysis"] = final
    return run_dir, results


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Reproduce all OECD ICIO outputs in a new staging folder."
    )
    parser.add_argument(
        "--project-root", type=Path, default=PROJECT_ROOT,
        help="Project root containing data/raw/OECD_ICIO.",
    )
    parser.add_argument(
        "--staging-root", type=Path, default=None,
        help="Staging parent (defaults to output/oecd_reproducibility_staging).",
    )
    args = parser.parse_args()
    run_dir, results = run_reproducibility_pipeline(
        args.project_root, args.staging_root
    )
    print(f"Staged outputs: {run_dir}")
    print(f"Validation checks: {len(results['validation'])} PASS")
    print(f"Final supplier rows: {len(results['final_supplier_analysis'])}")


if __name__ == "__main__":
    main()
