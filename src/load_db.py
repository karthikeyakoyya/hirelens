"""Loads the clean tables into DuckDB so the SQL pack in sql/ has something to run against."""
import duckdb

from config import CLEAN, DB_PATH


def build(db_path=DB_PATH, clean_dir=CLEAN):
    if db_path.exists():
        db_path.unlink()
    con = duckdb.connect(str(db_path))
    con.execute(f"CREATE TABLE applications AS SELECT * FROM read_csv_auto('{clean_dir / 'applications.csv'}', header=true)")
    con.execute(f"CREATE TABLE jobs AS SELECT * FROM read_csv_auto('{clean_dir / 'jobs.csv'}', header=true)")
    con.execute(f"CREATE TABLE data_quality AS SELECT * FROM read_csv_auto('{clean_dir / 'dq_report.csv'}', header=true)")
    return con


if __name__ == "__main__":
    con = build()
    for t in ["applications", "jobs", "data_quality"]:
        print(t, con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0], "rows")
    con.close()
