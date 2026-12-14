"""Step 2: extract each factor for every site and convert it to a normalized score (0 to 1).

Run `python factors.py` (after `python layers.py`) to write data/interim/site_factors.csv.
Each factor adds a raw column and a `<name>_score` column. A factor whose layer is not in
config.LAYERS is skipped.
"""
import os
import re

import geopandas as gpd
import numpy as np
import pandas as pd

import config as cg
from layers import load_layer
from sites import select_sites


def value_at_site(sites, layer, column):
    """The `column` value of the polygon each site falls in (NaN if none)."""
    joined = gpd.sjoin(sites[["geometry"]], layer[[column, "geometry"]], how="left", predicate="within")
    return joined[~joined.index.duplicated()][column]


def distance_to_layer_ft(sites, layer):
    """Distance in feet from each site to the nearest polygon in the layer (0 if inside)."""
    return sites.distance(layer.union_all())


def distance_score(distance_ft):
    for max_ft, score in cg.distance_scores:
        if distance_ft <= max_ft:
            return score
    return 0.0


def svi_score(value):
    if pd.isna(value):
        return np.nan   # no data
    for upper, score in cg.svi_scores:
        if value <= upper:
            return score


def cleanup_status_score(status):
    """Open/pending = 1, remediated or long-term monitoring = 0.5, closed = 0. Unknown status = NaN (no data)."""
    status = str(status).lower().strip()
    if status not in cg.cleanup_status_scores:      # not listed as written: ignore the land use restrictions note
        status = status.replace(" - land use restrictions", "")
    return cg.cleanup_status_scores.get(status, np.nan)


def decode_contaminants(text, code_names):
    """EnviroStor lists numeric codes of 5 to 7 digits (e.g. 30013); replace them with names. GeoTracker text is already names."""
    if pd.isna(text):
        return text
    return re.sub(r"\b\d{5,7}\b", lambda m: code_names.get(m.group(), m.group()), text)


def contaminant_score(text, spl_names, closed_lust):
    """Top-20% SPL = 1, then gasoline, VOCs, diesel, oil. Closed LUST sites or none specified = 0. Missing = NaN."""
    if pd.isna(text):
        return np.nan
    if closed_lust:
        return 0.0
    text = " ".join(text.split())    # tidy spaces, including non-breaking spaces copied from Excel
    names = [n.strip(" *") for n in re.split(r"\s*/\s*|,\s+|;\s*", text.lower())]
    if any(n in spl_names for n in names):
        return 1.0
    for pattern, score in cg.contaminant_keywords:
        if re.search(pattern, text, re.I):
            return score
    return 0.0   # e.g. "none specified"


def coastal_flooding(sites):
    """Most frequent flooding scenario that covers the site."""
    scenarios = [s for s in cg.coastal_scenarios if s[1] in cg.LAYERS]
    if not scenarios:
        return sites
    sites["coastal_scenario"] = "None"
    sites["coastal_score"] = 0.0
    for name, layer_name, score in reversed(scenarios):    # least frequent first, overwritten by more frequent
        inside = sites.within(load_layer(layer_name).union_all())
        sites.loc[inside, "coastal_scenario"] = name
        sites.loc[inside, "coastal_score"] = score
    return sites


def add_factors(sites):
    sites = sites.copy()

    # Site conditions
    lookup = pd.read_csv(cg.envirostor_lookup_file, sep="\t", encoding="cp1252", dtype=str)
    code_names = lookup[lookup["FIELD_NAME"] == "POTENTIAL_COC"].set_index("VALID_VALUE")["VALUE_DESCRIPTION"].to_dict()
    spl_names = set(pd.read_csv(cg.spl_top20_file)["name"])
    sites["contaminants"] = sites["POTENTIAL_CONTAMINANT"].map(lambda t: decode_contaminants(t, code_names))
    sites["cleanup_status_score"] = sites["STATUS"].map(cleanup_status_score)
    closed_lust = (sites["SITE_TYPE"].astype(str).str.lower() == "lust cleanup site") & (sites["cleanup_status_score"] == 0)
    sites["contaminant_score"] = [contaminant_score(t, spl_names, c) for t, c in zip(sites["contaminants"], closed_lust)]

    # Community importance
    sites["community_score"] = sites["in_project_area"].astype(float)

    # Social vulnerability
    if "svi" in cg.LAYERS:
        sites["svi_value"] = value_at_site(sites, load_layer("svi"), cg.LAYERS["svi"]["field"])
        sites["svi_score"] = sites["svi_value"].map(svi_score)

    # Flood hazard
    sites = coastal_flooding(sites)
    if "stormwater" in cg.LAYERS:
        sites["stormwater_score"] = sites.within(load_layer("stormwater").union_all()).astype(float)
    if "groundwater" in cg.LAYERS:
        sites["groundwater_depth"] = value_at_site(sites, load_layer("groundwater"), cg.LAYERS["groundwater"]["field"])
        sites["groundwater_score"] = sites["groundwater_depth"].map(cg.groundwater_scores).fillna(0.0)

    # Distance-based factors
    for name in cg.distance_factors:
        if name in cg.LAYERS:
            sites[f"{name}_dist_ft"] = distance_to_layer_ft(sites, load_layer(name))
            sites[f"{name}_score"] = sites[f"{name}_dist_ft"].map(distance_score)

    # Multiple sites nearby: another site within MULTIPLE_SITES_FT
    nearest = gpd.sjoin_nearest(sites[["geometry"]], sites[["geometry"]], how="left",
                                distance_col="nearest_site_ft", exclusive=True)
    sites["nearest_site_ft"] = nearest[~nearest.index.duplicated()]["nearest_site_ft"]
    sites["multiple_sites_score"] = (sites["nearest_site_ft"] <= cg.MULTIPLE_SITES_FT).astype(float)
    return sites


def main():
    result = add_factors(select_sites())
    out = os.path.join(cg.INTERIM, "site_factors.csv")
    result.drop(columns="geometry").to_csv(out, index=False)
    print(f"wrote {len(result)} sites to {out}")


if __name__ == "__main__":
    main()
