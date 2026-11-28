"""Runs every file in sql/ against the DuckDB database and saves each result to outputs/sql_results/."""
from pathlib import Path

import duckdb

from config import DB_PATH, OUT, ROOT

SQL_DIR = ROOT / "sql"


def run_all(db_path=DB_PATH, out_dir=OUT / "sql_results"):
    out_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path), read_only=True)
    results = {}
    for f in sorted(SQL_DIR.glob("*.sql")):
        df = con.execute(f.read_text()).df()
        df.to_csv(out_dir / f"{f.stem}.csv", index=False)
        results[f.stem] = df
    con.close()
    return results


if __name__ == "__main__":
    for name, df in run_all().items():
        print(f"{name:34s} {len(df):4d} rows")
