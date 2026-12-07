"""Step 0: read every map layer from wherever it lives and save a clean copy in one file.

Each layer listed in config (PROJECT_AREA and LAYERS) can be a shapefile, a GeoJSON or a
geodatabase layer. `prepare()` reprojects each one to config.CRS_PROJ, keeps only the features
near the project area, and writes them all to data/interim/layers.gpkg. Every later step reads
from that file, so the rest of the code never needs to know the original format.

Run from src/:
    python layers.py            prepare the layers (rerun whenever an input or config changes)
    python layers.py <path>     list the layers, coordinate system and fields of a file
"""
import os
import sys

import geopandas as gpd
import pyogrio
from pyproj import CRS

import config as cg


def read_source(source, area=None):
    """Read one source into the project CRS. `area` (a polygon in the project CRS) limits what is kept."""
    path, layer = str(source["path"]), source.get("layer")
    if not os.path.exists(path):
        raise FileNotFoundError(f"Layer file not found: {path}. Check the path in config.py.")
    crs = source.get("crs") or pyogrio.read_info(path, layer=layer)["crs"]
    if crs is None:
        raise ValueError(f'{path} has no coordinate system. Add "crs": "EPSG:xxxx" to its entry in config.py.')

    bbox = None
    if area is not None:    # only read features in the bounding box of the area (fast for large layers)
        bbox = tuple(gpd.GeoSeries([area], crs=cg.CRS_PROJ).to_crs(crs).total_bounds)
    gdf = gpd.read_file(path, layer=layer, bbox=bbox).set_crs(crs, allow_override=True).to_crs(cg.CRS_PROJ)
    if area is not None:
        gdf = gdf[gdf.intersects(area)]     # whole features are kept, so distances to them do not change
    return gdf


def prepare():
    """Write the project area and every layer in config.LAYERS to config.INTERIM_GPKG."""
    unit = CRS(cg.CRS_PROJ).axis_info[0].unit_name
    if "foot" not in unit:
        raise ValueError(f"CRS_PROJ ({cg.CRS_PROJ}) is in {unit}. Distances in config are in feet, so use a CRS in feet.")

    os.makedirs(cg.INTERIM, exist_ok=True)
    if os.path.exists(cg.INTERIM_GPKG):
        os.remove(cg.INTERIM_GPKG)

    project_area = read_source(cg.PROJECT_AREA)
    name_field = cg.PROJECT_AREA.get("name_field")
    project_area["name"] = project_area[name_field] if name_field else "project area"
    project_area[["name", "geometry"]].to_file(cg.INTERIM_GPKG, layer="project_area", driver="GPKG")
    print(f"project_area: {len(project_area)} polygons")

    study_area = project_area.union_all().buffer(cg.BUFFER_FT + cg.CLIP_MARGIN_FT)
    for name, source in cg.LAYERS.items():
        gdf = read_source(source, study_area)
        columns = [source["field"]] if "field" in source else []
        gdf[columns + ["geometry"]].to_file(cg.INTERIM_GPKG, layer=name, driver="GPKG")
        note = "" if len(gdf) else "   <-- nothing near the project area, check this layer"
        print(f"{name}: {len(gdf)} features kept{note}")
    print("wrote", cg.INTERIM_GPKG)


def load_layer(name):
    """Read a prepared layer (already in the project CRS) from config.INTERIM_GPKG."""
    if not os.path.exists(cg.INTERIM_GPKG) or name not in pyogrio.list_layers(cg.INTERIM_GPKG)[:, 0]:
        raise FileNotFoundError(f"Layer '{name}' is not in {cg.INTERIM_GPKG}. Run `python layers.py` first.")
    return gpd.read_file(cg.INTERIM_GPKG, layer=name)


def describe(path):
    """Print the layers, coordinate system and fields of a shapefile, GeoJSON or geodatabase."""
    for name, geometry_type in pyogrio.list_layers(path):
        info = pyogrio.read_info(path, layer=name)
        print(f"\n{name} ({geometry_type}) | {info['features']} features | CRS: {CRS(info['crs']).name if info['crs'] else 'none'}")
        print("  fields:", info["fields"].tolist())


if __name__ == "__main__":
    if len(sys.argv) > 1:
        describe(sys.argv[1])
    else:
        prepare()
