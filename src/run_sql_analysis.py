"""Run the DuckDB analytics against the committed final OECD CSV."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import re
import sys

import duckdb
import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_RELATIVE_PATH = Path("data/final/India_Austria_Supply_Chain_Analysis.csv")
OUTPUTS = {
    "foreign_input_dependency": ("foreign_input_dependency.csv", 50),
    "supplier_concentration_trends": ("supplier_concentration_trends.csv", 50),
    "concentration_change_2020_2024": ("concentration_change_2020_2024.csv", 10),
    "reporter_concentration_comparison": ("reporter_concentration_comparison.csv", 25),
    "top3_identified_foreign_suppliers": ("top3_identified_foreign_suppliers.csv", 150),
    "concentration_2024_industry_ranking": ("concentration_2024_industry_ranking.csv", 10),
}
EXPECTED_COLUMNS = [
    "year", "reporter_country", "industry_code", "industry_name",
    "supplier_code", "supplier_name_or_area",
    "intermediate_input_value_mn_usd", "total_industry_inputs_mn_usd",
    "supplier_share_of_total_inputs_pct", "domestic_or_foreign",
    "foreign_input_share_of_total_pct",
    "supplier_share_of_identified_foreign_inputs_pct", "is_row_aggregate",
    "source", "source_edition", "value_unit",
]
GROUP_KEYS = ["year", "reporter_country", "industry_code"]
SUPPLIER_KEY = GROUP_KEYS + ["supplier_code"]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _named_queries(path: Path) -> dict[str, str]:
    content = path.read_text(encoding="utf-8")
    marker = re.compile(r"(?m)^-- name: ([a-z0-9_]+)\s*$")
    matches = list(marker.finditer(content))
    if not matches:
        raise ValueError(f"No named SQL queries found in {path}")
    queries: dict[str, str] = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(content)
        query = content[match.end():end].strip()
        if not query:
            raise ValueError(f"Empty SQL query block: {match.group(1)}")
        queries[match.group(1)] = query
    return queries


class Validation:
    def __init__(self) -> None:
        self.rows: list[dict[str, str]] = []

    def check(self, name: str, passed: bool, actual, expected, detail: str = "") -> None:
        self.rows.append({
            "check": name,
            "status": "PASS" if passed else "FAIL",
            "actual": str(actual),
            "expected": str(expected),
            "detail": detail,
        })

    def frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.rows, columns=["check", "status", "actual", "expected", "detail"])


def _validate(
    connection: duckdb.DuckDBPyConnection,
    source_path: Path,
    source_hash_before: str,
    query_results: dict[str, pd.DataFrame],
) -> Validation:
    checks = Validation()
    table = "supply_chain_analysis"
    table_columns = connection.execute(f"PRAGMA table_info('{table}')").fetchdf()["name"].tolist()
    checks.check("Table column names", table_columns == EXPECTED_COLUMNS,
                 table_columns, EXPECTED_COLUMNS)

    row_count = int(connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
    checks.check("Source table row count", row_count == 4800, row_count, 4800)

    duplicate_keys = int(connection.execute(f"""
        SELECT COUNT(*) FROM (
            SELECT year, reporter_country, industry_code, supplier_code
            FROM {table}
            GROUP BY ALL
            HAVING COUNT(*) > 1
        )
    """).fetchone()[0])
    checks.check("Unique supplier-area row key", duplicate_keys == 0, duplicate_keys, 0)

    group_stats = connection.execute(f"""
        SELECT COUNT(*) AS groups,
               MIN(rows_per_group) AS min_rows,
               MAX(rows_per_group) AS max_rows
        FROM (
            SELECT year, reporter_country, industry_code, COUNT(*) AS rows_per_group
            FROM {table}
            GROUP BY year, reporter_country, industry_code
        )
    """).fetchone()
    group_coverage_ok = group_stats == (50, 96, 96)
    checks.check("Expected 50 groups with 96 supplier areas each", group_coverage_ok,
                 group_stats, (50, 96, 96))

    actual_years = connection.execute(f"SELECT DISTINCT year FROM {table} ORDER BY year").fetchnumpy()["year"].tolist()
    checks.check("Year coverage", actual_years == [2020, 2021, 2022, 2023, 2024],
                 actual_years, [2020, 2021, 2022, 2023, 2024])
    actual_reporters = connection.execute(f"SELECT DISTINCT reporter_country FROM {table} ORDER BY 1").fetchnumpy()["reporter_country"].tolist()
    checks.check("Reporter coverage", actual_reporters == ["Austria", "India"],
                 actual_reporters, ["Austria", "India"])
    actual_industries = connection.execute(f"SELECT DISTINCT industry_code FROM {table} ORDER BY 1").fetchnumpy()["industry_code"].tolist()
    expected_industries = ["C21", "C26", "C27", "C28", "C29"]
    checks.check("Industry coverage", actual_industries == expected_industries,
                 actual_industries, expected_industries)

    inconsistent_denominator_groups = int(connection.execute(f"""
        SELECT COUNT(*) FROM (
            SELECT year, reporter_country, industry_code
            FROM {table}
            GROUP BY year, reporter_country, industry_code
            HAVING COUNT(DISTINCT total_industry_inputs_mn_usd) <> 1
        )
    """).fetchone()[0])
    checks.check("Repeated industry denominator is constant within each group",
                 inconsistent_denominator_groups == 0, inconsistent_denominator_groups, 0,
                 "Queries use MAX for this repeated denominator; they do not sum it.")

    bad_share_groups = int(connection.execute(f"""
        SELECT COUNT(*) FROM (
            SELECT year, reporter_country, industry_code,
                   SUM(supplier_share_of_total_inputs_pct) AS total_share,
                   SUM(CASE WHEN supplier_share_of_identified_foreign_inputs_pct IS NOT NULL
                            THEN supplier_share_of_identified_foreign_inputs_pct ELSE 0 END)
                       AS identified_foreign_share
            FROM {table}
            GROUP BY year, reporter_country, industry_code
            HAVING ABS(total_share - 100.0) > 0.000001
                OR ABS(identified_foreign_share - 100.0) > 0.000001
        )
    """).fetchone()[0])
    checks.check("Stored percentage conventions reconcile", bad_share_groups == 0,
                 bad_share_groups, 0,
                 "Total supplier shares and identified-foreign shares each sum to 100%; fields are percentages.")

    bad_applicability = int(connection.execute(f"""
        SELECT COUNT(*) FROM {table}
        WHERE (domestic_or_foreign = 'domestic' OR is_row_aggregate)
              <> (supplier_share_of_identified_foreign_inputs_pct IS NULL)
    """).fetchone()[0])
    checks.check("Domestic and ROW identified-share applicability", bad_applicability == 0,
                 bad_applicability, 0)

    source_data = pd.read_csv(source_path)
    identified = source_data.loc[
        source_data["domestic_or_foreign"].eq("foreign")
        & ~source_data["is_row_aggregate"].astype(bool)
        & source_data["supplier_share_of_identified_foreign_inputs_pct"].notna()
    ].copy()
    expected_hhi = identified.groupby(GROUP_KEYS)[
        "supplier_share_of_identified_foreign_inputs_pct"
    ].apply(lambda shares: np.square(shares.to_numpy(dtype=float) / 100.0).sum())
    hhi_output = query_results["supplier_concentration_trends"].set_index(GROUP_KEYS)
    hhi_errors = (hhi_output["identified_foreign_supplier_hhi_0_1"] - expected_hhi).abs()
    max_hhi_error = float(hhi_errors.max())
    checks.check("HHI matches independent source-share calculation", max_hhi_error <= 1e-12,
                 max_hhi_error, "<= 1e-12",
                 "Sum of squared percentage shares after converting each share to a 0–1 fraction; domestic and ROW excluded.")
    hhi_min = float(hhi_output["identified_foreign_supplier_hhi_0_1"].min())
    hhi_max = float(hhi_output["identified_foreign_supplier_hhi_0_1"].max())
    checks.check("HHI range", 0 <= hhi_min <= hhi_max <= 1,
                 f"min={hhi_min}; max={hhi_max}", "0 <= HHI <= 1")

    top3 = query_results["top3_identified_foreign_suppliers"]
    # The SQL output intentionally carries no domestic/ROW flag; validate those
    # exclusions by checking every selected supplier against the source rows.
    source_flags = source_data[SUPPLIER_KEY + ["domestic_or_foreign", "is_row_aggregate"]]
    ranked_check = top3.merge(source_flags, on=SUPPLIER_KEY, how="left", validate="one_to_one")
    top3_ok = (
        len(top3) == 150
        and top3.groupby(GROUP_KEYS).size().eq(3).all()
        and top3["supplier_position"].between(1, 3).all()
        and ranked_check["domestic_or_foreign"].eq("foreign").all()
        and ~ranked_check["is_row_aggregate"].astype(bool).any()
    )
    checks.check("Top-three supplier ranking excludes domestic and ROW", bool(top3_ok),
                 f"rows={len(top3)}; groups={top3.groupby(GROUP_KEYS).ngroups}",
                 "150 rows; exactly 3 identified foreign areas in each of 50 groups")

    # Compare query ordinal positions and tie-aware RANK values to independent
    # pandas calculations on the original supplier-area rows.
    ranked_source = identified.sort_values(
        GROUP_KEYS + ["supplier_share_of_identified_foreign_inputs_pct", "supplier_code"],
        ascending=[True, True, True, False, True],
    ).copy()
    ranked_source["expected_position"] = ranked_source.groupby(GROUP_KEYS).cumcount() + 1
    ranked_source["expected_rank"] = ranked_source.groupby(GROUP_KEYS)[
        "supplier_share_of_identified_foreign_inputs_pct"
    ].rank(method="min", ascending=False).astype(int)
    expected_top3 = ranked_source.loc[ranked_source["expected_position"] <= 3,
                                      SUPPLIER_KEY + ["expected_position", "expected_rank"]]
    actual_top3 = top3.merge(expected_top3, on=SUPPLIER_KEY, how="left", validate="one_to_one")
    rank_ok = (
        actual_top3["expected_position"].notna().all()
        and actual_top3["supplier_position"].astype(int).equals(actual_top3["expected_position"].astype(int))
        and actual_top3["supplier_rank_with_ties"].astype(int).equals(actual_top3["expected_rank"].astype(int))
    )
    checks.check("ROW_NUMBER and RANK ordering", bool(rank_ok),
                 "SQL positions/ranks compared with pandas recomputation", "all match")

    for query_name, (filename, expected_rows) in OUTPUTS.items():
        frame = query_results[query_name]
        checks.check(f"Output non-empty: {filename}", not frame.empty, len(frame), f"> 0 rows")
        checks.check(f"Output row count: {filename}", len(frame) == expected_rows,
                     len(frame), expected_rows)

    source_hash_after = _sha256(source_path)
    checks.check("Original source CSV unchanged", source_hash_after == source_hash_before,
                 source_hash_after, source_hash_before, "SHA-256 before and after SQL execution.")
    return checks


def run(project_root: Path = PROJECT_ROOT, output_dir: Path | None = None) -> tuple[Path, pd.DataFrame]:
    root = project_root.resolve()
    source_path = root / SOURCE_RELATIVE_PATH
    if not source_path.is_file():
        raise FileNotFoundError(f"Required source CSV not found: {source_path}")
    target_dir = (output_dir.resolve() if output_dir else root / "output" / "sql")
    source_hash_before = _sha256(source_path)

    connection = duckdb.connect(database=":memory:")
    try:
        connection.execute((root / "sql" / "schema.sql").read_text(encoding="utf-8"))
        connection.execute(
            "INSERT INTO supply_chain_analysis "
            "SELECT * FROM read_csv_auto(?, header = true, sample_size = -1)",
            [str(source_path)],
        )
        named_queries = _named_queries(root / "sql" / "analysis_queries.sql")
        if set(named_queries) != set(OUTPUTS):
            raise ValueError(
                f"SQL query names do not match expected outputs: {sorted(named_queries)}"
            )
        results = {
            name: connection.execute(query).fetchdf()
            for name, query in named_queries.items()
        }
        validations = _validate(connection, source_path, source_hash_before, results).frame()
    finally:
        connection.close()

    target_dir.mkdir(parents=True, exist_ok=True)
    validation_path = target_dir / "sql_validation.csv"
    validations.to_csv(validation_path, index=False, encoding="utf-8-sig")
    failed = validations.loc[validations["status"].ne("PASS")]
    if not failed.empty:
        raise RuntimeError(
            f"SQL validation failed; analytical outputs were not written. "
            f"See {validation_path}\n{failed.to_string(index=False)}"
        )

    for query_name, (filename, _) in OUTPUTS.items():
        results[query_name].to_csv(
            target_dir / filename,
            index=False,
            encoding="utf-8-sig",
            float_format="%.12g",
        )
    return target_dir, validations


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Execute the project SQL analyses in DuckDB against the final OECD CSV."
    )
    parser.add_argument("--project-root", type=Path, default=PROJECT_ROOT)
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()
    output_dir, validation = run(args.project_root, args.output_dir)
    print(f"SQL outputs: {output_dir}")
    print(f"Queries executed: {len(OUTPUTS)}")
    print(f"Validation checks: {len(validation)} PASS")
    for query_name, (filename, _) in OUTPUTS.items():
        print(f"{filename}: {pd.read_csv(output_dir / filename).shape[0]} rows")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"SQL analysis failed: {error}", file=sys.stderr)
        raise
