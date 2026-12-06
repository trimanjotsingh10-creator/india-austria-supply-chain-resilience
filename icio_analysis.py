"""Reproducible OECD ICIO sourcing and bilateral-flow analysis.

Inputs are OECD ICIO 2026 SML tables. All monetary values are current USD,
millions. Cross-year comparisons are nominal and are not inflation-adjusted.
"""

from __future__ import annotations

from pathlib import Path
import re

import pandas as pd
from openpyxl import load_workbook


YEARS = range(2020, 2025)
COUNTRIES = {"IND": "India", "AUT": "Austria"}
ACTIVITIES = {
    "C21": "Manufacture of basic pharmaceutical products and pharmaceutical preparations",
    "C26": "Manufacture of computer, electronic and optical products",
    "C27": "Manufacture of electrical equipment",
    "C28": "Manufacture of machinery and equipment n.e.c.",
    "C29": "Manufacture of motor vehicles, trailers and semi-trailers",
}
INDUSTRIES = [f"{country}_{activity}" for activity in ACTIVITIES for country in COUNTRIES]
CORE_INDUSTRIES = [f"{country}_{activity}" for activity in ("C21", "C26") for country in COUNTRIES]
SELECTED_SAME_SECTOR_LINKS = [
    ("AUT_C28", "IND_C28", "Austria to India: Machinery"),
    ("IND_C28", "AUT_C28", "India to Austria: Machinery"),
    ("AUT_C26", "IND_C26", "Austria to India: Electronics"),
    ("IND_C26", "AUT_C26", "India to Austria: Electronics"),
    ("AUT_C27", "IND_C27", "Austria to India: Electrical equipment"),
    ("IND_C27", "AUT_C27", "India to Austria: Electrical equipment"),
    ("AUT_C29", "IND_C29", "Austria to India: Motor vehicles"),
    ("IND_C29", "AUT_C29", "India to Austria: Motor vehicles"),
]


def _record(checks: list[dict], scope: str, check: str, actual, expected, passed: bool, detail: str = "") -> None:
    checks.append({
        "scope": scope,
        "check": check,
        "status": "PASS" if passed else "FAIL",
        "actual": str(actual),
        "expected": str(expected),
        "detail": detail,
    })


class ValidationError(RuntimeError):
    """Raised when source validation fails before any output CSV is written."""

    def __init__(self, failed_checks: pd.DataFrame) -> None:
        self.failed_checks = failed_checks.copy()
        report = failed_checks.to_string(index=False)
        super().__init__(
            f"OECD ICIO validation failed; no output CSVs were published.\n{report}"
        )


def _source_mappings(workbook_path: Path) -> tuple[dict[str, str], set[str], list[dict]]:
    workbook = load_workbook(workbook_path, read_only=True, data_only=True)
    area_labels: dict[str, str] = {}
    for row in workbook["Area"].iter_rows(values_only=True):
        # OECD's Area sheet has two code/name pairs: C/D and F/G.
        for code_column in (2, 5):
            value = row[code_column] if len(row) > code_column else None
            number_column = 1 if code_column == 2 else 4
            name_column = code_column + 1
            if (
                value is not None
                and len(row) > number_column
                and isinstance(row[number_column], (int, float))
                and re.fullmatch(r"[A-Z0-9]{1,3}(?:_[A-Z])?", str(value).strip())
            ):
                workbook_code = str(value).strip()
                area_labels[workbook_code] = str(row[name_column]).strip()
    activity_codes: set[str] = set()
    mapping_checks: list[dict] = []
    activity_rows = list(workbook["Activities"].iter_rows(values_only=True))
    for code, expected_description in ACTIVITIES.items():
        matching = [row for row in activity_rows if len(row) > 3 and str(row[2]).strip() == code]
        actual_description = str(matching[0][3]).strip() if matching else ""
        activity_codes.update(
            str(row[2]).strip()
            for row in activity_rows
            if len(row) > 2 and row[2] is not None and isinstance(row[1], (int, float))
        )
        mapping_checks.append({
            "check": f"OECD activity mapping {code}",
            "actual": actual_description,
            "expected": expected_description,
            "passed": bool(matching) and actual_description == expected_description,
        })
    for code, expected_name in COUNTRIES.items():
        matching = []
        for row in workbook["Area"].iter_rows(values_only=True):
            for code_column, name_column in ((2, 3), (5, 6)):
                if len(row) > name_column and str(row[code_column]).strip() == code:
                    matching.append(str(row[name_column]).strip())
        mapping_checks.append({
            "check": f"OECD country mapping {code}",
            "actual": "; ".join(matching),
            "expected": expected_name,
            "passed": expected_name in matching,
        })
    workbook.close()
    return area_labels, activity_codes, mapping_checks


def _supplier_area(identifier: str, area_codes: set[str], activity_codes: set[str]) -> str | None:
    """Map a supplier row ID without splitting underscores inside codes."""
    for area in sorted(area_codes, key=len, reverse=True):
        prefix = f"{area}_"
        if identifier.startswith(prefix) and identifier[len(prefix):] in activity_codes:
            return area
    return None


def _summarise_year(data: pd.DataFrame, year: int, industry_columns: list[str],
                    expected_supplier_ids: set[str], area_labels: dict[str, str],
                    activity_codes: set[str], checks: list[dict]) -> pd.DataFrame:
    scope = str(year)
    missing_count = int(data[industry_columns].isna().sum().sum())
    _record(checks, scope, "Missing values in selected industry columns", missing_count, 0, missing_count == 0)
    duplicate_count = int(data["V1"].duplicated().sum())
    _record(checks, scope, "Duplicate supplier identifiers", duplicate_count, 0, duplicate_count == 0)

    supplier_rows = data.loc[data["V1"].astype(str).str.contains("_", regex=False)].copy()
    observed_ids = set(supplier_rows["V1"].astype(str))
    missing_ids = len(expected_supplier_ids - observed_ids)
    unexpected_ids = len(observed_ids - expected_supplier_ids)
    expected_count = len(expected_supplier_ids)
    _record(
        checks, scope, "Expected supplier-row coverage",
        f"{len(observed_ids)} rows; {missing_ids} expected IDs missing; {unexpected_ids} unexpected IDs",
        f"{expected_count} unique OECD area × activity rows; exact set match",
        observed_ids == expected_supplier_ids,
    )
    negative_count = int((supplier_rows[industry_columns] < 0).sum().sum())
    _record(checks, scope, "Nonnegative selected supplier inputs", negative_count, 0, negative_count == 0)

    supplier_rows["supplier_area"] = supplier_rows["V1"].astype(str).map(
        lambda identifier: _supplier_area(identifier, set(area_labels), activity_codes)
    )
    unmapped_count = int(supplier_rows["supplier_area"].isna().sum())
    _record(checks, scope, "Supplier identifiers map to OECD area/activity codes", unmapped_count, 0, unmapped_count == 0)
    results = []
    for industry in industry_columns:
        purchasing_country = industry[:3]
        values = supplier_rows[industry]
        total = float(values.sum())
        domestic = float(values.loc[supplier_rows["supplier_area"] == purchasing_country].sum())
        foreign = total - domestic  # Includes identified foreign supplier areas and ROW.
        row_inputs = float(values.loc[supplier_rows["supplier_area"] == "ROW"].sum())
        foreign_by_country = (
            supplier_rows.loc[
                ~supplier_rows["supplier_area"].isin([purchasing_country, "ROW"]),
                ["supplier_area", industry],
            ]
            .groupby("supplier_area", sort=True)[industry]
            .sum()
        )
        identified_foreign = float(foreign_by_country.sum())
        identified_shares = foreign_by_country / identified_foreign if identified_foreign > 0 else foreign_by_country
        all_foreign_shares = pd.concat([
            foreign_by_country,
            pd.Series({"ROW": row_inputs}) if row_inputs != 0 else pd.Series(dtype=float),
        ])
        all_foreign_shares = all_foreign_shares / foreign if foreign > 0 else all_foreign_shares
        primary_hhi = float((identified_shares ** 2).sum()) if identified_foreign > 0 else float("nan")
        row_inclusive_hhi = float((all_foreign_shares ** 2).sum()) if foreign > 0 else float("nan")
        largest_supplier = str(foreign_by_country.idxmax()) if not foreign_by_country.empty else ""
        largest_share = float(identified_shares.max() * 100) if not identified_shares.empty else float("nan")
        domestic_share = domestic / total * 100 if total > 0 else float("nan")
        foreign_share = foreign / total * 100 if total > 0 else float("nan")
        row_share = row_inputs / foreign * 100 if foreign > 0 else float("nan")
        reconciliation = domestic_share + foreign_share
        _record(
            checks, f"{year}:{industry}", "Domestic + foreign shares reconcile to 100%",
            f"{reconciliation:.12f}%", "100% ± 1e-8 percentage points",
            bool(pd.notna(reconciliation) and abs(reconciliation - 100) <= 1e-8),
        )
        identified_plus_row = identified_foreign + row_inputs
        _record(
            checks, f"{year}:{industry}", "Identified foreign supplier-code inputs + ROW equal total foreign inputs",
            f"{identified_plus_row:.10f}", f"{foreign:.10f}",
            abs(identified_plus_row - foreign) <= max(1e-7, abs(foreign) * 1e-10),
        )
        results.append({
            "Year": year,
            "Industry": industry,
            "Activity description": ACTIVITIES[industry[4:]],
            "Purchasing country": COUNTRIES[purchasing_country],
            "Total intermediate inputs (million current USD)": total,
            "Domestic intermediate inputs (million current USD)": domestic,
            "Foreign intermediate inputs including ROW (million current USD)": foreign,
            "Identified foreign supplier-code inputs (million current USD)": identified_foreign,
            "ROW inputs (million current USD)": row_inputs,
            "Domestic share of total intermediate inputs (%)": domestic_share,
            "Foreign share of total intermediate inputs including ROW (%)": foreign_share,
            "ROW share of total foreign inputs (%)": row_share,
            "Identified foreign supplier-code HHI (denominator: identified foreign supplier-code inputs)": primary_hhi,
            "Largest identified foreign supplier": largest_supplier,
            "Largest identified supplier OECD area label": area_labels.get(largest_supplier, "") if largest_supplier else "",
            "Largest identified supplier share (denominator: identified foreign supplier-code inputs, %)": largest_share,
            "ROW-inclusive foreign supplier HHI (denominator: all foreign inputs including ROW)": row_inclusive_hhi,
        })
    return pd.DataFrame(results)


def run_analysis(project_root: str | Path, output_dir: str | Path | None = None) -> dict[str, pd.DataFrame]:
    root = Path(project_root).resolve()
    raw = root / "data" / "raw" / "OECD_ICIO"
    # Preserve the historical default for existing notebook/script users. The
    # reproducibility runner passes a fresh staging directory so it never
    # overwrites the project's current processed outputs.
    processed = Path(output_dir).resolve() if output_dir is not None else root / "data" / "processed"
    processed.mkdir(parents=True, exist_ok=True)
    area_labels, activity_codes, mapping_checks = _source_mappings(raw / "ReadMe_ICIO_small.xlsx")
    expected_prefixes = set(area_labels)
    expected_supplier_ids = {f"{country}_{activity}" for country in expected_prefixes for activity in activity_codes}
    checks: list[dict] = []
    for mapping in mapping_checks:
        _record(checks, "OECD source workbook", mapping["check"], mapping["actual"], mapping["expected"], mapping["passed"])
    activity_mappings_present = set(ACTIVITIES) <= activity_codes
    _record(checks, "OECD source workbook", "Selected activity mappings are present", activity_mappings_present, True, activity_mappings_present)

    frames = []
    selected = sorted(set(INDUSTRIES))
    for year in YEARS:
        file_path = raw / f"{year}_SML.csv"
        data = pd.read_csv(file_path, usecols=["V1"] + selected)
        frames.append(_summarise_year(data, year, selected, expected_supplier_ids, area_labels, activity_codes, checks))
    expanded = pd.concat(frames, ignore_index=True)
    core = expanded.loc[expanded["Industry"].isin(CORE_INDUSTRIES)].copy().reset_index(drop=True)

    _record(checks, "All selected results", "All automated validation checks passed", None, "all PASS", True)
    validation = pd.DataFrame(checks)
    # Replace the summary status with the actual aggregate outcome.
    failed = int((validation.loc[validation["check"] != "All automated validation checks passed", "status"] == "FAIL").sum())
    summary_index = validation.index[validation["check"] == "All automated validation checks passed"][0]
    validation.loc[summary_index, ["status", "actual", "detail"]] = [
        "PASS" if failed == 0 else "FAIL", f"{failed} failed checks", "Validation summary",
    ]
    failed_checks = validation.loc[validation["status"] == "FAIL"]
    if not failed_checks.empty:
        raise ValidationError(failed_checks)

    # When a caller explicitly requests a separate output directory, fail
    # closed instead of replacing files already present there.
    output_files = [
        processed / "ICIO_Supplier_Concentration_2020_2024.csv",
        processed / "ICIO_Expanded_Industry_Trends_2020_2024.csv",
        processed / "ICIO_Validation_2020_2024.csv",
    ]
    if output_dir is not None:
        existing_outputs = [path for path in output_files if path.exists()]
        if existing_outputs:
            raise FileExistsError(
                "Refusing to overwrite staged output(s): "
                + ", ".join(str(path) for path in existing_outputs)
            )

    # Bilateral values are supplier-to-purchaser ICIO transactions, not customs trade values.
    bilateral_records = []
    for year in YEARS:
        matrix = pd.read_csv(raw / f"{year}_SML.csv", usecols=["V1"] + selected).set_index("V1")
        for supplier, purchaser, label in SELECTED_SAME_SECTOR_LINKS:
            bilateral_records.append({
                "Year": year,
                "Link type": "Selected same-sector link",
                "Supplier industry": supplier,
                "Purchasing industry": purchaser,
                "Direction and activity": label,
                "Bilateral ICIO intermediate-input flow (million current USD)": float(matrix.loc[supplier, purchaser]),
            })
    same_sector = pd.DataFrame(bilateral_records)

    # Full 5 × 5 selected activity grid in each direction for 2024; includes
    # the preserved same-sector links plus cross-sector links.
    matrix_2024 = pd.read_csv(raw / "2024_SML.csv", usecols=["V1"] + selected).set_index("V1")
    countries = ["IND", "AUT"]
    cross_records = []
    for supplier_country, purchaser_country in (("AUT", "IND"), ("IND", "AUT")):
        for supplier_activity in ACTIVITIES:
            supplier = f"{supplier_country}_{supplier_activity}"
            for purchaser_activity in ACTIVITIES:
                purchaser = f"{purchaser_country}_{purchaser_activity}"
                cross_records.append({
                    "Year": 2024,
                    "Link type": "Same-sector link" if supplier_activity == purchaser_activity else "Cross-sector link",
                    "Supplier industry": supplier,
                    "Supplier activity": ACTIVITIES[supplier_activity],
                    "Purchasing industry": purchaser,
                    "Purchasing activity": ACTIVITIES[purchaser_activity],
                    "Direction": f"{COUNTRIES[supplier_country]} to {COUNTRIES[purchaser_country]}",
                    "Bilateral ICIO intermediate-input flow (million current USD)": float(matrix_2024.loc[supplier, purchaser]),
                })
    cross_sector_2024 = pd.DataFrame(cross_records)

    # Publish only after every validation and analysis calculation has succeeded.
    core.to_csv(processed / "ICIO_Supplier_Concentration_2020_2024.csv", index=False)
    expanded.to_csv(processed / "ICIO_Expanded_Industry_Trends_2020_2024.csv", index=False)
    validation.to_csv(processed / "ICIO_Validation_2020_2024.csv", index=False)
    return {
        "core_concentration": core,
        "expanded_trends": expanded,
        "validation": validation,
        "selected_same_sector_links": same_sector,
        "bilateral_industry_matrix_2024": cross_sector_2024,
    }


if __name__ == "__main__":
    result = run_analysis(Path(__file__).resolve().parents[1])
    print(result["validation"]["status"].value_counts().to_dict())
    print("Processed tables written to data/processed/")
