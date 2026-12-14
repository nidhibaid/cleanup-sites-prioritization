# Cleanup sites prioritization

Ranks contaminated cleanup sites (EnviroStor and GeoTracker, California) in and around a project
area, using 12 factors in four groups: site conditions, social vulnerability, opportunity and flood hazard.

## Run it

```bash
uv sync
uv run main.py
```

This runs the five steps in order. Each can also be run on its own from `src/`:

| Step | Script | Writes |
|---|---|---|
| 0. Prepare map layers | `layers.py` | `data/interim/layers.gpkg` |
| 1. Select sites | `sites.py` | `data/interim/sites_clean.csv` |
| 2. Factors | `factors.py` | `data/interim/site_factors.csv` |
| 3. Scores and ranks | `scoring.py` | `data/outputs/site_scores.csv` |
| 4. Summary and map | `report.py` | `data/outputs/ranking_summary.csv`, `priority_map.png` |

All settings are in `src/config.py`.

## Folders

```
data/                 (not in git)
  inputs/             what you download or receive; the code never changes it
    <MMDDYYYY>_sites/EnviroStorCleanupSites/
    <MMDDYYYY>_sites/GeoTrackerDownload/
    ...your map layers (geodatabase, shapefiles, GeoJSON)
  interim/            made by the code, safe to delete
  outputs/            final tables and map from the latest run
  runs/               saved copies of results, one folder per experiment: <date>_<name>
lookups/              small reference tables (ATSDR top-20% substance list)
src/                  the code
```

## Use it for a new project

1. **Download the sites.** Unzip both downloads into `data/inputs/<MMDDYYYY>_sites/`, using the download date.
   Keep the folder names as they unzip: `EnviroStorCleanupSites` and `GeoTrackerDownload`.
   - EnviroStor: https://www.envirostor.dtsc.ca.gov/public/data_download
     ([glossary](https://www.envirostor.dtsc.ca.gov/public/Envirostor%20Glossary.pdf))
   - GeoTracker: https://geotracker.waterboards.ca.gov/datadownload
     ([documentation](https://geotracker.waterboards.ca.gov/GeoTrackerPublicDataDownloadDocumentation.pdf))
2. **Put your map layers in `data/inputs/`.** Each one can be a shapefile, a GeoJSON, or a layer in a geodatabase.
   They can be in any coordinate system and cover any extent; step 0 reprojects and trims them.
3. **Edit the "EDIT FOR YOUR PROJECT" block at the top of `src/config.py`:**
   - `SITES_DATE`: the date in your sites folder name.
   - `CRS_PROJ`: a projected coordinate system in feet for your area (for California, the State Plane zone in US feet).
   - `PROJECT_AREA`: where your project area polygon is.
   - `LAYERS`: where each factor's layer is, and the name of the field it reads.
     Not sure of a layer or field name? Run `python layers.py <path to file>` from `src/` to list them.
   - No layer for a factor? Delete its line in `LAYERS` and in `factor_category`.
4. **Run** `uv run main.py`. Step 0 prints how many features of each layer are near the project area.
   A layer with 0 features usually means the wrong file or one that does not cover your area.

Score tables, weights and scenarios are further down in `config.py` and can be changed there.

`site_scores.csv` has two kinds of ranking. `survey_rank_1` to `survey_rank_3` use the community survey weights
(one per survey method). `rank_1` to `rank_8` and `mean_rank` test other weights, to show how stable the ranking is.
`ranking_summary.csv` has only the ranks. Its `best_rank`, `worst_rank` and `scenarios_in_top` cover the 8 test scenarios.

`uv run src/export_excel.py` rebuilds the scoring in Excel, with formulas, to check the code by hand. Each run saves a new
dated file in `data/outputs/excel/`. Its "Read Me" tab shows which CSV each tab comes from.

`main.py` overwrites the results each time. To keep them, run `uv run src/save_run.py <name>` afterwards. It copies the
results, an Excel version and the settings used to `data/runs/<date>_<name>/`.

`src/qaqc_sites.py` compares the site list with the original San Mateo analysis and is not part of the main run.
