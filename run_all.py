"""Runs the whole project in order. Usage:  python run_all.py"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
STEPS = [
    ("Simulate raw exports", "src/generate_data.py"),
    ("Clean and merge", "src/clean.py"),
    ("Load DuckDB", "src/load_db.py"),
    ("Run SQL pack", "src/run_queries.py"),
    ("Compute KPIs", "src/kpis.py"),
    ("Screening audit", "src/screening_audit.py"),
    ("Watchlist alerts", "src/alerts.py"),
    ("Weekly and monthly reports", "src/reports.py"),
    ("Excel workbook", "src/build_excel.py"),
    ("Looker Studio files", "src/export_looker.py"),
    ("Static charts", "src/charts.py"),
    ("Dashboard", "src/build_dashboard.py"),
]

for label, script in STEPS:
    print(f"\n=== {label} ===", flush=True)
    r = subprocess.run([sys.executable, str(ROOT / script)], cwd=ROOT / "src")
    if r.returncode:
        sys.exit(f"Stopped: {script} failed")
print("\nDone. Open dashboard/index.html and outputs/HireLens_Workbook.xlsx")
