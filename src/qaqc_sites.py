"""QA/QC: why does the new site list differ from the original 428 sites?

Only for the San Mateo project: it needs the baseline files in data/inputs/baseline/.
Classifies every original-only and new-only site and writes CSVs to data/outputs/qaqc/.
Run from src/ (after `uv run layers.py`):  uv run qaqc_sites.py
"""
import os

import geopandas as gpd
import pandas as pd

import config as cg
import sites as st

def normalise_status(s: pd.Series) -> pd.Series:
    """Upper-case, strip, and drop the ' - LAND USE RESTRICTIONS' suffix the original list carried."""
    return s.astype(str).str.upper().str.strip().str.replace(r"\s*-\s*LAND USE RESTRICTIONS$", "", regex=True)


def main():
    os.makedirs(cg.qaqc_folder, exist_ok=True)
    project_area = st.load_project_area()
    raw = st.to_gdf(st.load_all_sites())
    raw["dist_ft"] = raw.distance(project_area.union_all())
    raw_unique = raw.drop_duplicates("GLOBAL_ID").set_index("GLOBAL_ID")

    new = st.select_sites(project_area=project_area, all_sites=st.load_all_sites())
    old = pd.read_csv(cg.original_sites_csv, encoding="utf-8-sig")
    old["GLOBAL_ID"] = old["GLOBAL ID"].astype(str)
    new["GLOBAL_ID"] = new["GLOBAL_ID"].astype(str)

    old_ids, new_ids = set(old["GLOBAL_ID"]), set(new["GLOBAL_ID"])
    print(f"original: {len(old_ids)}  new: {len(new_ids)}  in both: {len(old_ids & new_ids)}  "
          f"original-only: {len(old_ids - new_ids)}  new-only: {len(new_ids - old_ids)}")

    # ---- Test 1: why is each original-only site missing? -------------------------------------
    def reason(row):
        gid = row["GLOBAL_ID"]
        if row["Source"] in ("Jessica - enviro",):
            return "manually added (not in any download)"
        if row["Source"] == "ENVIROSTAR - Hazardous":
            return "DTSC hazardous-waste record (HWTS), not in EnviroStor cleanup download"
        if gid not in raw_unique.index:
            return "Global ID not in current sites.txt files"
        d = raw_unique.loc[gid, "dist_ft"]
        if d > cg.BUFFER_FT:
            return f"farther than {cg.BUFFER_FT} ft from project area"
        return "unexplained"

    old_only = old[~old["GLOBAL_ID"].isin(new_ids)].copy()
    old_only["reason"] = old_only.apply(reason, axis=1)
    old_only["dist_ft_now"] = old_only["GLOBAL_ID"].map(raw_unique["dist_ft"]).round(0)
    print("\nTest 1 - original-only sites by reason:")
    print(old_only["reason"].value_counts().to_string())
    far = old_only[old_only["reason"].str.startswith("farther")]
    if len(far):
        print(f"  'farther' sites are {far.dist_ft_now.min():.0f}-{far.dist_ft_now.max():.0f} ft from the "
              f"project area (original reach implies a larger boundary or buffer)")
    old_only.to_csv(os.path.join(cg.qaqc_folder, "original_only_with_reason.csv"), index=False)

    # ---- Test 2: do the new-only sites look like a site-type filter? -------------------------
    new_only = new[~new["GLOBAL_ID"].isin(old_ids)].copy()
    print("\nTest 2 - new-only sites (after excluding", cg.EXCLUDE_SITE_TYPES, ") by SITE_TYPE:")
    print(new_only["SITE_TYPE"].value_counts().to_string())
    print("  original list's SITE_TYPE values:", sorted(old["SITE_TYPE"].dropna().astype(str).str.upper().unique()))
    new_only.drop(columns="geometry").to_csv(os.path.join(cg.qaqc_folder, "new_only.csv"), index=False)

    # ---- Test 3: for sites in both, did coordinates / status change? -------------------------
    both = old.merge(new, on="GLOBAL_ID", suffixes=("_old", "_new"))
    dcoord = (both["LATITUDE_old"] - both["LATITUDE_new"]).abs() + (both["LONGITUDE_old"] - both["LONGITUDE_new"]).abs()
    status_diff = normalise_status(both["STATUS_old"]) != normalise_status(both["STATUS_new"])
    print(f"\nTest 3 - sites in both: {len(both)}; coordinates changed: {(dcoord > 1e-5).sum()}; "
          f"status changed (after normalising case and LUR suffix): {status_diff.sum()}")
    both.loc[status_diff, ["GLOBAL_ID", "STATUS_old", "STATUS_new"]].to_csv(
        os.path.join(cg.qaqc_folder, "status_differences.csv"), index=False)

    # ---- Test 4: what buffer would reproduce the original reach? -----------------------------
    old_in_raw = raw_unique.reindex(old["GLOBAL_ID"]).dropna(subset=["dist_ft"])
    print("\nTest 4 - distance (ft) to project area of the original sites that are in the downloads:")
    print(old_in_raw["dist_ft"].describe().round(0).to_string())


if __name__ == "__main__":
    main()
