"""Optional: keep a dated copy of the current results, so an experiment can be looked up later.

Run from the repo root after the main pipeline, with a short name for the experiment:
    uv run src/save_run.py cleanup_status
This makes data/runs/<YYYY-MM-DD>_cleanup_status/ with the result tables, the map, an Excel version and the
config.py that was used. It stops if that folder already exists, so nothing is overwritten.
"""
import shutil
import sys
from datetime import date

import config as cg
from export_excel import build

FILES = [cg.INTERIM / "sites_clean.csv", cg.INTERIM / "site_factors.csv",
         cg.INTERIM / "scenario_factor_scores.csv", cg.INTERIM / "survey_factor_scores.csv",
         cg.OUTPUTS / "site_scores.csv", cg.OUTPUTS / "ranking_summary.csv", cg.OUTPUTS / "priority_map.png",
         cg.REPO_ROOT / "src" / "config.py"]


def main():
    if len(sys.argv) != 2:
        sys.exit("Give the experiment a short name, for example: uv run src/save_run.py cleanup_status")
    name = f"{date.today()}_{sys.argv[1]}"
    folder = cg.REPO_ROOT / "data" / "runs" / name
    folder.mkdir(parents=True)
    for file in FILES:
        shutil.copy2(file, folder)
    build(folder / f"{name}.xlsx")
    print(f"saved {folder}")


if __name__ == "__main__":
    main()
