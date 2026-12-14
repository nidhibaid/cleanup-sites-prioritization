from pathlib import Path

# Folder Structure. All paths are relative to the repo root (the parent of src/)
REPO_ROOT = Path(__file__).resolve().parent.parent
INPUTS = REPO_ROOT / "data" / "inputs"      # everything you download or receive; never written by the code
INTERIM = REPO_ROOT / "data" / "interim"    # made by the code, safe to delete
OUTPUTS = REPO_ROOT / "data" / "outputs"    # final tables and maps
LOOKUPS = REPO_ROOT / "lookups"             # small reference tables kept in git


############################## EDIT FOR YOUR PROJECT ##############################

# Sites download: data/inputs/<SITES_DATE>_sites/ holding the EnviroStorCleanupSites and
# GeoTrackerDownload folders exactly as they unzip. SITES_DATE is the download date as MMDDYYYY.
SITES_DATE = "02092024"

# Spatial settings. CRS_PROJ must be a projected CRS in feet, because every distance below is in feet.
CRS_PROJ = "EPSG:6420"      # NAD83(HARN) / California zone 3, units = US feet
BUFFER_FT = 5280            # sites within this distance of the project area are kept (1 mile)
CLIP_MARGIN_FT = 5280       # layers are kept this far beyond the buffer; must exceed the largest scored distance

# Site types left out
EXCLUDE_SITE_TYPES = ["Non-Case Information", "Sampling Point - Public", "Single-Walled UST"]

# Optional: score a fixed list of sites instead of selecting them by buffer (for example, to reproduce a
# published list). Give a CSV with one row per site. SITE_LIST_COLUMNS renames its columns to the standard
# names: SITE NAME, GLOBAL_ID, SITE_TYPE, STATUS, ADDRESS, CITY, LATITUDE, LONGITUDE, POTENTIAL_CONTAMINANT,
# POTENTIAL_MEDIA. Leave SITE_LIST_FILE = None to select sites from the downloads (the normal run).
SITE_LIST_FILE = None       # e.g. INPUTS / "baseline" / "Site_data_428.csv"
SITE_LIST_COLUMNS = {}      # e.g. {"GLOBAL ID": "GLOBAL_ID", "Potential Contaminant": "POTENTIAL_CONTAMINANT"}

# Where each map layer comes from. A source is a shapefile or GeoJSON:
#     {"path": INPUTS / "schools.shp"}
# or one layer of a geodatabase:
#     {"path": INPUTS / "MyData.gdb", "layer": "Schools"}
# Add "crs": "EPSG:xxxx" only if the file does not store its own coordinate system.
# To see what a file holds (layers, coordinate system, fields): python layers.py <path>
INPUTS_GDB = INPUTS / "Inputs_Final.gdb"

# The project area polygon(s). "name_field" is the column naming each community (leave it out if there is none).
PROJECT_AREA = {"path": INPUTS_GDB, "layer": "ProjectArea_Project", "name_field": "name"}

# One entry per factor. "field" is the column the factor reads. Delete an entry (and the factor's line in
# factor_category below) if your project does not have that layer.
LAYERS = {
    "svi": {"path": INPUTS_GDB, "layer": "BlockGroup_SVI_BayArea_Project", "field": "RPL_THEMES"},   # CDC percentile, 0-1
    "stormwater": {"path": INPUTS_GDB, "layer": "BSPolyDissolved_integer_Project"},                  # any polygon = flooding
    # San Mateo and Santa Clara counties combined (USGS, doi.org/10.5066/P9H5PBXP). One county alone misses Palo Alto.
    "groundwater": {"path": INPUTS / "groundwater" / "San_Mateo_Santa_Clara_mhhw_noghb_slr0p00m_Kh0p1mday_wtbins.shp", "field": "wtdepth"},
    "school": {"path": INPUTS_GDB, "layer": "Landmarks_School_Project"},
    "residential": {"path": INPUTS_GDB, "layer": "AllResidentialZones_Project"},
    "green_space": {"path": INPUTS_GDB, "layer": "Landmarks_Park_Project"},
    "opportunity_zone": {"path": INPUTS_GDB, "layer": "FnlOZTracts_Project"},
    # Coastal flooding (Our Coast Our Future, present day = slr000), one flood-hazard shapefile per scenario
    "coastal_w000": {"path": INPUTS / "flooding" / "v2.1" / "sfb_fldhazd_slr000_w000.shp"},
    "coastal_w001": {"path": INPUTS / "flooding" / "v2.1" / "sfb_fldhazd_slr000_w001.shp"},
    "coastal_w020": {"path": INPUTS / "flooding" / "v2.1" / "sfb_fldhazd_slr000_w020.shp"},
    "coastal_w100": {"path": INPUTS / "flooding" / "v2.1" / "sfb_fldhazd_slr000_w100.shp"},
}

# Baselines from the original Excel/GIS analysis. Only used by qaqc_sites.py, not by the main run.
original_sites_csv = INPUTS / "baseline" / "Site_data_428.csv"
gis_factor_results_csv = INPUTS / "baseline" / "GIS_factor_results.csv"

############################## END OF PROJECT SETTINGS ##############################


# Derived paths
SITES_FOLDER = INPUTS / f"{SITES_DATE}_sites"
INTERIM_GPKG = INTERIM / "layers.gpkg"      # every layer above, in CRS_PROJ, cut down to the study area
qaqc_folder = OUTPUTS / "qaqc"

class SiteColumns:
    SITE_NAME = 'SITE NAME'
    SOURCE = 'SOURCE'
    GLOBAL_ID = 'GLOBAL_ID'
    SITE_TYPE = 'SITE_TYPE'
    STATUS = 'STATUS'
    ADDRESS = 'ADDRESS'
    CITY = 'CITY'
    LATITUDE = 'LATITUDE'
    LONGITUDE = 'LONGITUDE'
    POTENTIAL_CONTAMINANT = 'POTENTIAL_CONTAMINANT'
    POTENTIAL_MEDIA = 'POTENTIAL_MEDIA'
    ALL = [
        SITE_NAME,
        GLOBAL_ID,
        SITE_TYPE,
        STATUS,
        ADDRESS,
        CITY,
        LATITUDE,
        LONGITUDE,
        POTENTIAL_CONTAMINANT,
        POTENTIAL_MEDIA,
    ]

sc = SiteColumns()
Envirostor_folder = "EnviroStorCleanupSites"
Envirostor_columns_mapping = {
    'PROJECT_NAME': sc.SITE_NAME,
'ENVIROSTOR_ID': sc.GLOBAL_ID,
'POTENTIAL_COC': sc.POTENTIAL_CONTAMINANT,
'POTENTIAL_MEDIA_AFFECTED': sc.POTENTIAL_MEDIA,
}
Envirostor_columns_to_use = sc.ALL


Geotracker_folder = "GeoTrackerDownload"
Geotracker_columns_mapping = {
    'BUSINESS_NAME': sc.SITE_NAME,
    'CASE_TYPE': sc.SITE_TYPE,
    'POTENTIAL_CONTAMINANTS_OF_CONCERN': sc.POTENTIAL_CONTAMINANT,
    'POTENTIAL_MEDIA_OF_CONCERN': sc.POTENTIAL_MEDIA,
}
Geotracker_columns_to_use = sc.ALL

sites_file = "sites.txt"


## Score tables (normalized scores, 0 to 1). Edit here to change how factors are scored.
# Coastal flooding: (scenario, layer in LAYERS, score). Listed most to least frequent flooding.
coastal_scenarios = [("MHHW", "coastal_w000", 1.00), ("Annual storm", "coastal_w001", 0.75),
                     ("5% AEP", "coastal_w020", 0.50), ("1% AEP", "coastal_w100", 0.25)]

# Factors scored by distance to the nearest polygon of the layer with the same name in LAYERS.
distance_factors = ["school", "residential", "green_space", "opportunity_zone"]

# Distance factors: (max distance in feet, normalized score). Beyond the last row = 0.
distance_scores = [(0, 1.0), (250, 0.8), (500, 0.6), (1000, 0.4), (2000, 0.2)]
MULTIPLE_SITES_FT = 250

# SVI RPL_THEMES quartiles: (upper bound, normalized score). Bounds are inclusive.
svi_scores = [(0.25, 0.00), (0.50, 0.33), (0.75, 0.67), (1.00, 1.00)]

groundwater_scores = {"0 m; emergent": 1.0, "0-1 m; very shallow": 0.8, "1-2 m; shallow": 0.6,
                      "2-5 m; moderate": 0.4, ">5 m; deep": 0.2}   # anything else (marine/tidal, none) = 0

# Site-condition factors
cleanup_status_scores = {   # keys are lower-case STATUS text. Not listed = no data.
    # open or pending agency action
    "active": 1.0, "open - inactive": 1.0, "open - site assessment": 1.0, "inactive - needs evaluation": 1.0,
    "open - remediation": 1.0, "open - assessment & interim remedial action": 1.0,
    "inactive - action required": 1.0, "refer: rwqcb": 1.0, "refer: other agency": 1.0,
    "refer: rcra": 1.0, "refer: 1248 local agency": 1.0, "refer: epa": 1.0,
    # remediated, long-term monitoring or operation and maintenance
    "open - long term management": 0.5, "open - verification monitoring": 0.5,
    "open - closed/with monitoring": 0.5, "certified / operation & maintenance": 0.5,
    "certified o&m - land use restrictions only": 0.5,
    "completed - case closed - land use restrictions": 0.5,     # contamination may remain
    # closed
    "completed - case closed": 0.0, "no further action": 0.0, "no action required": 0.0,
    "certified": 0.0, "inactive - withdrawn": 0.0,
}

# Contaminant ranking: Top-20% ATSDR SPL first (1.0), then the first matching keyword below, else 0.
spl_top20_file = LOOKUPS / "spl_top20.csv"
contaminant_keywords = [
    (r"gasoline", 0.8),
    (r"chlorinated|solvent|volatile|vinyl chloride|dichloro|trichloro|tetrachloro|ethylene", 0.6),   # VOCs
    (r"diesel", 0.4),
    (r"\boil\b", 0.2),
]
envirostor_lookup_file = SITES_FOLDER / Envirostor_folder / "lookup_table.txt"   # codes -> contaminant names


## Scoring: weights and robustness scenarios. Factor names match the `<factor>_score` columns made by factors.py.
factor_category = {
    "cleanup_status": "Site Conditions", "multiple_sites": "Site Conditions", "contaminant": "Site Conditions",
    "svi": "Social Vulnerability", "school": "Social Vulnerability", "residential": "Social Vulnerability",
    "green_space": "Opportunity", "opportunity_zone": "Opportunity", "community": "Opportunity",
    "coastal": "Flood Hazard", "stormwater": "Flood Hazard", "groundwater": "Flood Hazard",
}

def _by_category(weights):
    return {factor: weights[category] for factor, category in factor_category.items()}

weights_equal = _by_category({"Site Conditions": 1, "Social Vulnerability": 1, "Opportunity": 1, "Flood Hazard": 1})
weights_cat_1_2 = _by_category({"Site Conditions": 2, "Social Vulnerability": 2, "Flood Hazard": 2, "Opportunity": 1})
weights_cat_1_3 = _by_category({"Site Conditions": 3, "Social Vulnerability": 3, "Flood Hazard": 2, "Opportunity": 1})
weights_factor_1_3 = {factor: 1 for factor in factor_category}
weights_factor_1_3.update({f: 3 for f in ["multiple_sites", "contaminant", "school", "residential", "svi", "stormwater"]})
weights_factor_1_3.update({f: 2 for f in ["coastal", "groundwater", "cleanup_status"]})

# Community survey weights: factor -> (Method 1 overall scaled, Method 2 index scaled, Method 3 binned).
# Survey names that differ: "within neighborhood" = community, "potential for development" = opportunity_zone.
# The survey's "site type" (0.4, 0.3, 0.35) is left out because it is not one of the 12 factors scored here.
survey_weights = {
    "contaminant": (1.0, 1.0, 1.0), "school": (1.0, 1.0, 1.0), "svi": (0.9, 0.9, 1.0),
    "groundwater": (0.8, 0.8, 0.7), "community": (0.8, 0.8, 0.7), "cleanup_status": (0.8, 0.7, 0.7),
    "stormwater": (0.7, 0.8, 0.7), "coastal": (0.7, 0.7, 0.7), "residential": (0.7, 0.7, 0.7),
    "multiple_sites": (0.6, 0.6, 0.7), "green_space": (0.3, 0.4, 0.35), "opportunity_zone": (0.3, 0.4, 0.35),
}

# (label, score used where data is missing: 0 = assume no risk, 1 = assume highest risk, weights)
scenarios = [
    ("Equal weighting", 0, weights_equal), ("Equal weighting", 1, weights_equal),
    ("1-2 weighting by category", 0, weights_cat_1_2), ("1-2 weighting by category", 1, weights_cat_1_2),
    ("1-3 weighting by category", 0, weights_cat_1_3), ("1-3 weighting by category", 1, weights_cat_1_3),
    ("1-3 weighting by factor", 0, weights_factor_1_3), ("1-3 weighting by factor", 1, weights_factor_1_3),
]

## Robustness test of the method choices (robustness.py). See docs/ROBUSTNESS_SPEC.md.
TEST_MULTIPLE_SITES_FT = [250, 1000]            # another site within this distance = 1
TEST_DISTANCE_METHODS = ["fixed", "graded"]     # fixed = 1 within FIXED_DISTANCE_FT, else 0. graded = distance_scores above
FIXED_DISTANCE_FT = 1000
TEST_NO_DATA_SCORES = [0, 0.5, 1]
TEST_FLOOD_WEIGHT = True                        # False leaves out the optional flood weight test
weights_flood_2 = _by_category({"Site Conditions": 1, "Social Vulnerability": 1, "Opportunity": 1, "Flood Hazard": 2})
TOP_FRACTION = 0.10                             # priority group = top 10% of sites

## Final method, chosen after the robustness test. Used by final_rankings.py.
FINAL_MULTIPLE_SITES_FT = 250
FINAL_DISTANCE_METHOD = "graded"
FINAL_NO_DATA_SCORE = 0.5
