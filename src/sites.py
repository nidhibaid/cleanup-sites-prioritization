"""Step 1: build the clean site list used by every factor.

Pipeline: load EnviroStor + GeoTracker -> GeoDataFrame -> keep sites within
BUFFER_FT of the project area -> flag sites inside the project area ->
drop non-cleanup site types -> dedupe by GLOBAL_ID (separate Global IDs stay separate sites).

If config.SITE_LIST_FILE is set, that fixed list is used as it is (no buffer, no site-type
filter); only the project-area flag is added.

Run `uv run sites.py` (after `uv run layers.py`) to write data/interim/sites_clean.csv.
"""
import os

import geopandas as gpd
import pandas as pd

import config as cg
from layers import load_layer
from load import load_and_select

# Most severe first. Used to choose which record to keep if a GLOBAL_ID repeats.
_SEVERITY_ORDER = ["open", "active", "inactive", "long term", "certified", "completed", "closed"]


def load_all_sites() -> pd.DataFrame:
    """EnviroStor + GeoTracker, harmonised columns, one row per source record."""
    envirostor = load_and_select(cg.Envirostor_folder, cg.Envirostor_columns_mapping, cg.Envirostor_columns_to_use)
    geotracker = load_and_select(cg.Geotracker_folder, cg.Geotracker_columns_mapping, cg.Geotracker_columns_to_use)
    combined = pd.concat([envirostor, geotracker], ignore_index=True)
    # IDs mix numeric (EnviroStor) and text (GeoTracker); keep them all as strings so joins/dedup are safe.
    combined["GLOBAL_ID"] = combined["GLOBAL_ID"].astype(str).str.strip()
    return combined


def to_gdf(df: pd.DataFrame, crs: str = cg.CRS_PROJ) -> gpd.GeoDataFrame:
    """DataFrame with LATITUDE/LONGITUDE (WGS84) -> projected GeoDataFrame. 
        Drops rows without coordinates."""
    df = df.dropna(subset=["LATITUDE", "LONGITUDE"]).copy()
    gdf = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df["LONGITUDE"], df["LATITUDE"]), crs=4326)
    return gdf.to_crs(crs)


def load_project_area() -> gpd.GeoDataFrame:
    """Project area polygons with a `name` column, as prepared by layers.py."""
    return load_layer("project_area")


def _severity_rank(status) -> int:
    s = str(status).lower()
    for i, key in enumerate(_SEVERITY_ORDER):
        if key in s:
            return i
    return len(_SEVERITY_ORDER)


def dedupe_by_global_id(sites: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """One row per GLOBAL_ID. Contaminants are combined; the most 
        severe status is kept."""
    sites = sites.copy()
    sites["_sev"] = sites["STATUS"].map(_severity_rank)
    sites = sites.sort_values(["GLOBAL_ID", "_sev"])
    combined = (
        sites.groupby("GLOBAL_ID")["POTENTIAL_CONTAMINANT"]
        .agg(lambda s: "; ".join(dict.fromkeys(x for x in s.dropna().astype(str) if x.strip())) or None)
    )
    out = sites.drop_duplicates("GLOBAL_ID", keep="first").drop(columns="_sev")
    out["POTENTIAL_CONTAMINANT"] = out["GLOBAL_ID"].map(combined)
    return out


def load_site_list(path=None, columns=None) -> pd.DataFrame:
    """A fixed list of sites from a CSV, with its columns renamed to the standard names."""
    path = cg.SITE_LIST_FILE if path is None else path
    columns = cg.SITE_LIST_COLUMNS if columns is None else columns
    site_list = pd.read_csv(path, encoding="utf-8-sig").rename(columns=columns)
    missing = [c for c in cg.sc.ALL if c not in site_list]
    if missing:
        raise KeyError(f"{path} has no column {missing}. Add the file's own column names to SITE_LIST_COLUMNS in config.py.")
    site_list["GLOBAL_ID"] = site_list["GLOBAL_ID"].astype(str).str.strip()
    return site_list


def add_community(sites: gpd.GeoDataFrame, project_area: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Community Importance needs the *unbuffered* boundary, and which community the site is in."""
    joined = gpd.sjoin(sites[["GLOBAL_ID", "geometry"]], project_area[["name", "geometry"]],
                       how="left", predicate="within")
    community = joined.drop_duplicates("GLOBAL_ID").set_index("GLOBAL_ID")["name"]
    sites["community"] = sites["GLOBAL_ID"].map(community)
    sites["in_project_area"] = sites["community"].notna().astype(int)
    return sites


def select_sites(buffer_ft: float = cg.BUFFER_FT, project_area: gpd.GeoDataFrame | None = None,
                 all_sites: pd.DataFrame | None = None, site_list: pd.DataFrame | None = None) -> gpd.GeoDataFrame:
    """Sites within `buffer_ft` of the project area, with `in_project_area` and `community` columns.

    If `site_list` is given (or config.SITE_LIST_FILE is set), that fixed list is returned instead.
    """
    project_area = load_project_area() if project_area is None else project_area
    if site_list is None and cg.SITE_LIST_FILE is not None:
        site_list = load_site_list()
    if site_list is not None:
        sites = to_gdf(site_list)
        print(f"Fixed site list: {len(site_list)} sites, {len(site_list) - len(sites)} dropped for missing coordinates")
        return add_community(sites, project_area).sort_values("SITE NAME").reset_index(drop=True)

    all_sites = load_all_sites() if all_sites is None else all_sites

    sites = to_gdf(all_sites)
    # One merged buffer polygon: a site near two communities cannot be joined twice.
    buffer_poly = project_area.geometry.buffer(buffer_ft).union_all()
    sites = sites[sites.within(buffer_poly)].copy()
    sites = sites[~sites["SITE_TYPE"].isin(cg.EXCLUDE_SITE_TYPES)].copy()

    sites = add_community(sites, project_area)
    return dedupe_by_global_id(sites).sort_values("SITE NAME").reset_index(drop=True)


def main():
    result = select_sites()
    print(f"{len(result)} sites; {result.in_project_area.sum()} inside the project area")
    print(result["community"].value_counts(dropna=False).to_dict())
    out = os.path.join(cg.INTERIM, "sites_clean.csv")
    result.drop(columns="geometry").to_csv(out, index=False)
    print("wrote", out)
    return result


if __name__ == "__main__":
    main()
