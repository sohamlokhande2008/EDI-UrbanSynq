"""Prepare a small slice of the public Building Data Genome Project 2 (BDG2).

Reads the large BDG2 files with DuckDB, picks a few educational buildings with
the most complete hourly electricity data, and writes SMALL Parquet files that
can live in the repository. The deployed app must never load the full dataset.

Usage (from the repository root):
    python scripts/prepare_bdg2.py \
        --electricity path/to/electricity_cleaned.csv \
        --metadata path/to/metadata.csv \
        --out data/bdg2_processed --n 4

Requires: duckdb (pip install duckdb). PyArrow is not needed for writing,
DuckDB writes the Parquet itself.

BDG2 layout (verify against the files you download): metadata.csv has one row
per building (building_id, site_id, primaryspaceusage, sqm, ...). The
electricity file is WIDE: a `timestamp` column and one column per building_id
holding hourly kWh. If your copy differs, adjust the column names below.

Source: Miller et al. (2020), Scientific Data 7, 368. Cite it and check the
dataset licence before using it in the report.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

USAGE_COLUMN = "primaryspaceusage"
EDUCATION_VALUE = "Education"
MIN_HOURS = 6000  # skip buildings with fewer valid hourly readings than this


def prepare(electricity: str, metadata: str, out_dir: str, n: int = 4) -> list[str]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()

    # 1. Long format: timestamp, building_id, kwh  (drops empty readings explicitly)
    con.execute(
        f"""
        CREATE TABLE long AS
        SELECT timestamp, building_id, kwh FROM (
            UNPIVOT (SELECT * FROM read_csv_auto('{electricity}'))
            ON COLUMNS(* EXCLUDE (timestamp))
            INTO NAME building_id VALUE kwh
        )
        WHERE kwh IS NOT NULL AND kwh >= 0
        """
    )

    # 2. Pick educational buildings ranked by completeness, then by name for ties
    con.execute(
        f"""
        CREATE TABLE chosen AS
        SELECT m.building_id, m.site_id, m.{USAGE_COLUMN} AS primaryspaceusage, m.sqm,
               COUNT(*) AS valid_hours, AVG(l.kwh) AS mean_kwh
        FROM read_csv_auto('{metadata}') m
        JOIN long l ON l.building_id = m.building_id
        WHERE m.{USAGE_COLUMN} = '{EDUCATION_VALUE}'
        GROUP BY ALL
        HAVING COUNT(*) >= {MIN_HOURS}
        ORDER BY valid_hours DESC, m.building_id
        LIMIT {int(n)}
        """
    )
    chosen = con.execute("SELECT building_id FROM chosen").fetchall()
    if not chosen:
        raise SystemExit(
            f"No '{EDUCATION_VALUE}' buildings with >= {MIN_HOURS} hourly readings found. "
            "Check the file paths and column names."
        )

    # 3. Write small Parquet files
    series = out / "bdg2_education_hourly.parquet"
    meta = out / "bdg2_education_metadata.parquet"
    con.execute(
        f"""COPY (SELECT l.timestamp, l.building_id, l.kwh
                   FROM long l JOIN chosen c USING (building_id)
                   ORDER BY l.building_id, l.timestamp)
            TO '{series}' (FORMAT PARQUET, COMPRESSION ZSTD)"""
    )
    con.execute(f"COPY (SELECT * FROM chosen ORDER BY building_id) TO '{meta}' (FORMAT PARQUET)")

    for f in (series, meta):
        print(f"wrote {f} ({f.stat().st_size / 1024:.0f} KB)")
    print("buildings:", [c[0] for c in chosen])
    return [c[0] for c in chosen]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--electricity", required=True, help="BDG2 wide hourly electricity CSV")
    ap.add_argument("--metadata", required=True, help="BDG2 metadata CSV")
    ap.add_argument("--out", default="data/bdg2_processed")
    ap.add_argument("--n", type=int, default=4, help="number of buildings (3 to 5)")
    args = ap.parse_args()
    prepare(args.electricity, args.metadata, args.out, args.n)


if __name__ == "__main__":
    main()
